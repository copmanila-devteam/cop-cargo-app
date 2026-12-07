"""
CarGo Operations Reports.

GET /reports/                 -> the React app (built into static/ops_reports/ + templates/ops_reports/index.html)
GET /reports/api/records/     -> cashier records as JSON for the app
    ?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD   (default: Jan 1 of this year .. today, Asia/Manila)

The records come from the SAME queryset as the Accountant dashboard's Export button
(cashier.views.AccountingView.post): approved trips only, and users outside Campus Main
see only their own campus, except Accounting, Management and Admin, who see every campus. Keep the two in step so the report and the .xlsx never disagree.
"""
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db.models import Count
from django.middleware.csrf import get_token
from django.urls import reverse
from django.http import Http404, HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from Account.auth import Usertype
from Account.models import UserType
from cashier.models import CargoDetails, Cashier, Matrix, RemarksList

from .insights import build_insights

# Roles allowed to open the reports. ACNT = Accountant, FI = Finance, PTR = Pastor,
# ADMIN = Admin, MGMT = Management. Leaders (LE) are sent back to their own landing page.
INSIGHT_WEEKS = 3  # recent window the original recommendation models use (WoW: 3 weeks)
MODEL_HISTORY_WEEKS = 52  # a year of history for the demand, attendance, membership, allocation and data-quality models
INSIGHT_CACHE_SECONDS = 300
# Insight kinds that reveal subsidy amounts: never sent to Pastors.
AMOUNT_INSIGHT_KINDS = {"risk", "allocation", "quality"}
ALLOWED_TYPES = {"ACNT", "FI", "PTR", "ADMIN", "MGMT"}

# Page ids of the React app (frontend/src/lib/types.ts VIEWS, minus the overview, which is /reports/ itself).
# A test keeps the two lists equal.
REPORT_VIEWS = {
    "approvals", "campuses", "payouts", "leaders", "vehicles", "records", "settings", "definitions", "releases", "email",
    "alerts", "reconcile", "roster", "liveboard", "issues", "fares", "audit", "health", "backups", "approval-pages",
}

# Pastor and Cashier (Finance) always see only their designated campus, even when it is Campus Main.
CAMPUS_LOCKED_TYPES = {"PTR", "FI"}

# Roles that always see every campus and may filter by any of them (others see all campuses only when assigned to Campus Main).
ALL_CAMPUS_TYPES = {"ADMIN", "MGMT", "ACNT"}


# Roles allowed to open Settings & permissions (account list = personal data).
USER_ADMIN_TYPES = {"ADMIN"}


def _can_list_users(user):
    return user.is_superuser or getattr(user, "type", None) in USER_ADMIN_TYPES


def _allowed(user):
    return user.is_superuser or getattr(user, "type", None) in ALLOWED_TYPES


def _parse_date(value, default):
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"Bad date {value!r}; use YYYY-MM-DD")


def cashier_queryset(user, start, end):
    """Mirror of AccountingView.post (the Export button)."""
    qs = (
        Cashier.objects
        .select_related("leader", "start_location", "campus", "service_schedule__campus", "vehicle", "subsidy_type")
        .prefetch_related("images")
        .filter(date__gte=start, date__lte=end, approved_by__isnull=False)
        .order_by("-time_arrived")
    )
    return _restrict_campus(qs, user)


def _restrict_campus(qs, user):
    """Pastor and Cashier only see their designated campus. Other users outside Campus Main
    (and not Admin/Management/Accounting) only see their own campus too."""
    campus = getattr(user, "campus", None)
    if user.is_superuser or getattr(user, "type", None) in ALL_CAMPUS_TYPES or campus is None:
        return qs
    if getattr(user, "type", None) in CAMPUS_LOCKED_TYPES or campus.name != "Campus Main":
        qs = qs.filter(campus=campus)
    return qs


def approvals_queue(user, start, end):
    """Bookings not approved yet: pending (awaiting a decision) or rejected. Counts only, no personal data."""
    qs = _restrict_campus(
        Cashier.objects
        .select_related("campus", "service_schedule")
        .filter(date__gte=start, date__lte=end, approved_by__isnull=True),
        user,
    )
    items = []
    for c in qs:
        day, time = _service_parts(c)
        when = timezone.localtime(c.time_arrived).date() if c.time_arrived else c.date
        items.append({
            "date": when.isoformat(),
            "campus": (c.campus.name if c.campus else "").removeprefix("Campus ").strip(),
            "service_day": day,
            "service_time": time,
            "status": "rejected" if c.rejected else "pending",
        })
    return items


def _service_parts(cashier):
    """"Campus Main | Sunday | 03:00 PM" -> ("Sunday", "03:00 PM"), same text as the export."""
    s = cashier.service_schedule
    if not s:
        return "", ""
    return s.get_days_display(), s.time.strftime("%I:%M %p")


ROLE_REMARK_TYPES = ("PTR", "FI", "ACNT")  # Pastor, Finance (cashier), Accountant


def role_remarks_for(cashier_ids):
    """Latest remark per role for many cashiers in one query (same rule as cashier.remarks_views.get_role_remarks)."""
    out = {}
    entries = (
        RemarksList.objects.filter(cashier_id__in=cashier_ids, user__isnull=False, user__type__in=ROLE_REMARK_TYPES)
        .select_related("user")
        .order_by("timestamp")
    )
    for r in entries:  # ascending, so the latest remark of each role wins
        u = r.user
        out.setdefault(r.cashier_id, {})[u.type] = {
            "text": r.description,
            "by": f"{u.first_name or ''} {u.last_name or ''}".strip() or u.email,
            "at": timezone.localtime(r.timestamp).strftime("%Y-%m-%dT%H:%M"),
        }
    return out


def to_record(cashier, attendees, request, role_remarks=None):
    leader = cashier.leader
    name = f"{leader.first_name or ''} {leader.last_name or ''}".strip() if leader else ""
    arrived = timezone.localtime(cashier.time_arrived) if cashier.time_arrived else None
    day, time = _service_parts(cashier)
    campus = cashier.campus.name if cashier.campus else ""
    passengers = sorted(
        ({"name": " ".join(p for p in (a.first_name, a.middle_name or "", a.last_name) if p), "cop_id": a.cop_id} for a in attendees if a),
        key=lambda p: p["name"].lower(),
    )
    return {
        "leader_name": name,
        "origin": cashier.start_location.name if cashier.start_location else "",
        "campus": campus.removeprefix("Campus ").strip(),
        "service_day": day,
        "service_time": time,
        "arrived_at": arrived.strftime("%Y-%m-%dT%H:%M") if arrived else "",
        "vehicle_type": cashier.vehicle.name if cashier.vehicle else "",
        "members": len(attendees),
        "subsidy_amount": int(cashier.subsidy_amount or 0),
        "amount_released": int(cashier.amount_released or 0),
        "remarks": (cashier.remarks or "").strip(),
        # Proof-of-attendance photos, as absolute URLs the browser can open.
        "images": [request.build_absolute_uri(img.image.url) for img in cashier.images.all()],
        # Passenger names and COP IDs, for the proof-of-attendance window.
        "passengers": passengers,
        "plate_num": cashier.plate_num or "",
        "subsidy_type": cashier.subsidy_type.name if cashier.subsidy_type else "",
        # Latest remark from each role: {"PTR": {text, by, at} | None, "FI": ..., "ACNT": ...}
        "role_remarks": {role: (role_remarks or {}).get(role) for role in ROLE_REMARK_TYPES},
    }


def collect_records(request, start, end):
    """Approved bookings in the range, as record dicts, scoped to what this user may see."""
    cashiers = [c for c in cashier_queryset(request.user, start, end) if c.time_arrived]
    attendees_by_cashier = {}
    details = (
        CargoDetails.objects.filter(cashier_id__in=[c.id for c in cashiers])
        .select_related("cargo__attendee")
        .order_by("id")
    )
    for d in details:
        attendees_by_cashier.setdefault(d.cashier_id, []).append(d.cargo.attendee if d.cargo_id else None)
    remarks_by_cashier = role_remarks_for([c.id for c in cashiers])
    return [to_record(c, attendees_by_cashier.get(c.id, []), request, remarks_by_cashier.get(c.id)) for c in cashiers]


@login_required(login_url="login-cargo")
@require_GET
def insights_api(request):
    """Model-based recommendations over the last INSIGHT_WEEKS weeks, for the viewer's own scope."""
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    today = timezone.localdate()
    cache_key = f"ops-insights:{request.user.pk}:{today.isoformat()}"
    result = cache.get(cache_key)
    if result is None:
        history = collect_records(request, today - timedelta(weeks=MODEL_HISTORY_WEEKS), today)
        recent_since = (today - timedelta(weeks=INSIGHT_WEEKS)).isoformat()
        recent = [record for record in history if record["arrived_at"][:10] >= recent_since]
        result = build_insights(recent, today, history=history, subsidy_budget=getattr(settings, "OPS_REPORTS_SUBSIDY_BUDGET", None))
        cache.set(cache_key, result, INSIGHT_CACHE_SECONDS)
    if _hides_amounts(request.user):
        result = {**result, "insights": [i for i in result["insights"] if i["kind"] not in AMOUNT_INSIGHT_KINDS]}
    return JsonResponse(result)


@login_required(login_url="login-cargo")
@require_GET
def records_api(request):
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    today = timezone.localdate()
    try:
        start = _parse_date(request.GET.get("start_date"), date(today.year, 1, 1))
        end = _parse_date(request.GET.get("end_date"), today)
    except ValueError as exc:
        return HttpResponseBadRequest(str(exc))
    if start > end:
        return HttpResponseBadRequest("start_date is after end_date")

    records = collect_records(request, start, end)
    if _hides_amounts(request.user):
        for r in records:
            r["subsidy_amount"] = 0
            r["amount_released"] = 0
    return JsonResponse({"exported_at": today.isoformat(), "records": records, "approvals": approvals_queue(request.user, start, end), "viewer": {**_viewer(request.user), "csrf": get_token(request), "logout_url": reverse("logout-cargo")}})


def _hides_amounts(user):
    """Pastors do not see subsidy amounts; the API withholds them, not just the screens."""
    return not user.is_superuser and getattr(user, "type", None) == "PTR"


def _viewer(user):
    """Who is looking, so the app can hide pages this role may not open."""
    return {
        "email": user.email,
        "name": (user.get_full_name() or "").strip() or user.email,
        "type": getattr(user, "type", ""),
        "role": "Admin" if user.is_superuser else dict(UserType.usertype_choices).get(getattr(user, "type", ""), ""),
        "can_settings": _can_list_users(user),
    }


@login_required(login_url="login-cargo")
@require_GET
def reports_app(request, view=None):
    """Every page has its own address (/reports/ and /reports/<view>/); each loads the same bundle, which opens that page."""
    if not _allowed(request.user):
        return redirect(Usertype.get(getattr(request.user, "type", ""), "/"))
    if view is not None and view not in REPORT_VIEWS:
        raise Http404("No such report page")
    return render(request, "ops_reports/index.html")


@login_required(login_url="login-cargo")
@require_GET
def users_api(request):
    """Read-only list of portal accounts for Settings & permissions. Changes are made in Django admin."""
    if not _can_list_users(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    me = request.user
    role_names = dict(UserType.usertype_choices)
    access = {
        "allowed_types": sorted(ALLOWED_TYPES),
        "user_admin_types": sorted(USER_ADMIN_TYPES),
        "all_campus_types": sorted(ALL_CAMPUS_TYPES),
        "roles": [{"code": c, "name": n} for c, n in UserType.usertype_choices],
    }
    users = []
    for u in UserType.objects.select_related("campus").order_by("type", "first_name", "last_name"):
        users.append({
            "id": u.id,
            "name": f"{u.first_name or ''} {u.last_name or ''}".strip() or u.email,
            "email": u.email,
            "type": u.type,
            "role": "Admin" if u.is_superuser else role_names.get(u.type, u.type),
            "campus": u.campus.name if u.campus else "",
            "active": bool(u.is_active),
            "active_leader": bool(u.is_active_leader),
            "reports_access": u.is_superuser or u.type in ALLOWED_TYPES,
            "all_campuses": u.is_superuser or u.type in ALL_CAMPUS_TYPES or (u.campus is not None and u.campus.name == "Campus Main"),
            "last_login": timezone.localtime(u.last_login).strftime("%Y-%m-%d") if u.last_login else None,
            "admin_url": f"/admin/Account/usertype/{u.id}/change/" if me.is_staff else None,
        })
    return JsonResponse({"can_list": True, "me": me.email, "access": access, "users": users})


@login_required(login_url="login-cargo")
@require_GET
def fares_api(request):
    """Read-only fare matrix for the Fare matrix page. Prices are changed in Django admin."""
    if not _can_list_users(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    fares = [
        {"city": m.city.name if m.city else "", "campus": m.campus.name if m.campus else "",
         "vehicle": str(m.vehicle) if m.vehicle else "", "price": float(m.peso_price)}
        for m in Matrix.objects.select_related("city", "campus", "vehicle").order_by("campus__name", "city__name")
    ]
    return JsonResponse({"fares": fares})


# ──────────────────────────────────────────────────────────────
# Management Email API
# ──────────────────────────────────────────────────────────────

@login_required(login_url="login-cargo")
@require_GET
def management_email_api(request):
    """
    Build the weekly management email body as JSON for the Email Draft page.
    Requires Management (MGMT) or Admin role.
    Query params: week=YYYY-MM-DD (Monday of the week), decisions=... (optional)
    """
    # Only Management and Admin can generate the management email
    user_type = getattr(request.user, "type", None)
    if not request.user.is_superuser and user_type not in {"MGMT", "ADMIN"}:
        return JsonResponse({"error": "Not allowed"}, status=403)

    today = timezone.localdate()
    week_str = request.GET.get("week")
    if not week_str:
        return JsonResponse({"error": "Missing 'week' parameter (YYYY-MM-DD)"}, status=400)

    try:
        week_start = date.fromisoformat(week_str)
    except ValueError:
        return JsonResponse({"error": "Invalid week format, use YYYY-MM-DD"}, status=400)

    # Week must be a Monday
    if week_start.weekday() != 0:
        return JsonResponse({"error": "Week must be a Monday"}, status=400)

    decisions = request.GET.get("decisions", "")

    # Collect records for the 3-week window ending with the requested week
    start = week_start - timedelta(weeks=2)
    end = week_start + timedelta(days=6)
    records = collect_records(request, start, end)
    approvals = approvals_queue(request.user, start, end)

    # Build unpaid rule from settings
    from cashier.models import UnpaidRule
    unpaid_rule = getattr(settings, "UNPAID_RULE", "short")

    # Get insights for the requested week
    insights_data = None
    if week_start <= today - timedelta(weeks=1):
        # Only generate insights for complete weeks (not current running week)
        insights_data = build_insights(
            [r for r in records if r["arrived_at"] and r["arrived_at"] < week_start.isoformat()],
            week_start
        )

    # Generate the email using the same logic as the frontend
    # We'll build the email data structure here
    email_data = _build_management_email_data(records, week_start, unpaid_rule, decisions, insights_data)

    return JsonResponse({
        "week": week_str,
        "subject": email_data["subject"],
        "body": email_data["body"],
        "approvals": approvals,
    })


def _build_management_email_data(records, week_start, unpaid_rule, decisions, insights_data=None):
    """Build management email data (subject + body) from records."""
    from datetime import timedelta

    def _week_start_monday(d):
        return d - timedelta(days=d.weekday())

    # Get the 3 weeks: current week, previous week, week before that
    weeks = [week_start - timedelta(weeks=2), week_start - timedelta(weeks=1), week_start]

    def _agg_for_week(w_start):
        w_end = w_start + timedelta(days=6)
        week_records = [r for r in records if r.get("arrived_at") and w_start <= date.fromisoformat(r["arrived_at"][:10]) <= w_end]
        trips = len(week_records)
        if trips == 0:
            return {
                "trips": 0, "att": 0, "leaders": 0, "released": 0,
                "late": 0, "unpaidN": 0, "unpaidAmt": 0
            }

        att = sum(r.get("members", 0) for r in week_records)
        leaders = len({r.get("leader_name") for r in week_records if r.get("leader_name")})
        released = sum(r.get("amount_released", 0) for r in week_records)
        late = sum(1 for r in week_records if r.get("remarks") and "LATE" in r["remarks"].upper())

        # Unpaid calculation
        if unpaid_rule == "short":
            unpaid = sum(1 for r in week_records if r.get("subsidy_amount", 0) > 0 and r.get("amount_released", 0) < r.get("subsidy_amount", 0))
            unpaid_amt = sum(r.get("subsidy_amount", 0) - r.get("amount_released", 0) for r in week_records if r.get("subsidy_amount", 0) > 0 and r.get("amount_released", 0) < r.get("subsidy_amount", 0))
        else:
            unpaid = sum(1 for r in week_records if r.get("amount_released", 0) == 0)
            unpaid_amt = sum(r.get("subsidy_amount", 0) for r in week_records if r.get("amount_released", 0) == 0)

        return {
            "trips": trips,
            "att": att,
            "leaders": leaders,
            "released": released,
            "late": late,
            "unpaidN": unpaid,
            "unpaidAmt": unpaid_amt,
        }

    A = [_agg_for_week(w) for w in weeks]
    prev, cur = A[1], A[2]

    # YTD
    ytd_records = [r for r in records if r.get("arrived_at") and date.fromisoformat(r["arrived_at"][:10]) <= week_start + timedelta(days=6)]
    ytd_agg = _agg_for_week(date(week_start.year, 1, 1))
    active_weeks = len(set(r.get("wk") for r in ytd_records if r.get("wk"))) or 1

    # Build email body using the same template logic
    MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']

    def dLong(s):
        d = date.fromisoformat(s)
        return f"{MONTHS[d.month - 1]} {d.day}"

    def dShortMon(s):
        d = date.fromisoformat(s)
        return f"{['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][d.month - 1]} {d.day}"

    def isoWeek(monday):
        d = date.fromisoformat(monday) + timedelta(days=3)
        jan4 = date(d.year, 1, 4)
        return 1 + ((d - jan4).days - 3 + ((jan4.weekday() + 6) % 7)) // 7

    def weekRange(monday):
        d = date.fromisoformat(monday)
        end = d + timedelta(days=6)
        if d.month == end.month:
            return f"{MONTHS[d.month - 1]} {d.day} – {end.day}, {end.year}"
        return f"{MONTHS[d.month - 1]} {d.day} – {MONTHS[end.month - 1]} {end.day}, {end.year}"

    def peso(n):
        return f"₱{int(n):,}"

    def num(n):
        return f"{int(n):,}"

    def pct(a, b):
        return f"{(a / b * 100) if b else 0:.0f}%"

    def per(amount, count):
        return amount / count if count else 0

    def change(a, b):
        if not b:
            return "—"
        pct_change = ((a - b) / b) * 100
        return f"{'+' if pct_change >= 0 else '−'}{abs(pct_change):.1f}%"

    def withChange(vals, fmt):
        return [fmt(vals[i]) + (f" ({change(vals[i], vals[i-1])})" if i > 0 else "") for i in range(len(vals))]

    labels = [f"Week {isoWeek(w.isoformat())}" for w in weeks]
    spend = "down" if cur["released"] < prev["released"] else "up" if cur["released"] > prev["released"] else "flat"
    attendance = "rose" if cur["att"] > prev["att"] else "fell" if cur["att"] < prev["att"] else "held steady"

    # Build HTML body
    body_parts = [
        "<p>Good day,</p>",
        f"<p>Here is the CarGo Operational Performance Report for Week {isoWeek(week_start.isoformat())} ({weekRange(week_start.isoformat())}). Summary: spending is {spend} on last week ({peso(cur['released'])} vs {peso(prev['released'])}), while attendance {attendance} ({num(cur['att'])} members vs {num(prev['att'])}).</p>",
        f"<p><b>Year-to-Date (Jan 1 – {dLong((week_start + timedelta(days=6)).isoformat())}):</b></p>",
        f"<ul><li><b>Total disbursed:</b> {peso(ytd_agg['released'])} across {num(ytd_agg['trips'])} trips ({num(ytd_agg['att'])} members), average {peso(per(ytd_agg['released'], ytd_agg['att']))} per member.</li>",
        f"<li><b>Weekly average:</b> ~{peso(ytd_agg['released'] / active_weeks)} over {active_weeks} weeks with trips.</li>",
        f"<li><b>Unpaid:</b> {num(ytd_agg['unpaidN'])} trips, {peso(ytd_agg['unpaidAmt'])} {'below the subsidy amount' if unpaid_rule == 'short' else 'with nothing released'}.</li></ul>",
        f"<p><b>Last 3 Weeks ({' → '.join(labels)}):</b></p>",
        _html_table(['Metric'] + labels, [
            ['Disbursed'] + withChange([a['released'] for a in A], peso),
            ['Trips'] + [num(a['trips']) for a in A],
            ['Members'] + withChange([a['att'] for a in A], num),
            ['Leaders'] + [num(a['leaders']) for a in A],
            ['Late check-ins'] + [f"{a['late']} of {a['trips']}" + (f" ({round(a['late'] / a['trips'] * 100)}%)" if a['trips'] else "") for a in A],
            ['Unpaid trips'] + [f"{a['unpaidN']} of {a['trips']}" for a in A],
        ]),
        f"<p><b>Week on week ({labels[1]} → {labels[2]}):</b></p>",
        _html_table(['Metric', f"{labels[1]} ({dShortMon(weeks[1].isoformat())})", f"{labels[2]} ({dShortMon(week_start.isoformat())})", 'Change'], [
            ['Trips', num(prev['trips']), num(cur['trips']), f"{'+' if cur['trips'] - prev['trips'] >= 0 else ''}{cur['trips'] - prev['trips']}"],
            ['Members', num(prev['att']), num(cur['att']), change(cur['att'], prev['att'])],
            ['Disbursed', peso(prev['released']), peso(cur['released']), change(cur['released'], prev['released'])],
            ['Avg released per trip', peso(per(prev['released'], prev['trips'])), peso(per(cur['released'], cur['trips'])), change(per(cur['released'], cur['trips']), per(prev['released'], prev['trips']))],
            ['Avg released per member', peso(per(prev['released'], prev['att'])), peso(per(cur['released'], cur['att'])), change(per(cur['released'], cur['att']), per(prev['released'], prev['att']))],
        ]),
    ]

    # Add insights if available
    if insights_data and insights_data.get("available") and insights_data.get("insights"):
        body_parts.append(
            "<p><b>Model-based outlook:</b> <i>(statistical models on the last 3 weeks of bookings; indicative, to be verified)</i></p>"
        )
        body_parts.append("<ul>")
        for i in insights_data["insights"]:
            body_parts.append(f"<li><b>{i['title']}.</b> {i['detail']}</li>")
        body_parts.append("</ul>")

    body_parts.append(f"<p><b>Decisions needed:</b></p>")
    body_parts.append(f"<p>{decisions.replace(chr(10), '<br>')}</p>")
    body_parts.append("<p>Figures come from the CarGo portal's approved cashier records and can still change if cashiers add or correct entries.</p>")
    body_parts.append("<p>Thank you,<br>Frances Emmanuel Callado</p>")

    subject = f"CarGo Operational Performance Report – {weekRange(week_start.isoformat())}"
    body = "\n".join(body_parts)

    return {"subject": subject, "body": body}


def _html_table(head, rows):
    CELL = 'border:1px solid #c9d2ce;padding:6px 10px;vertical-align:top;'
    th = ''.join(f'<th style="{CELL}text-align:{ "left" if i == 0 else "right"};background:#e6f3ed;font-weight:bold">{h}</th>' for i, h in enumerate(head))
    trs = ''.join(
        '<tr>' + ''.join(
            f'<td style="{CELL}text-align:{ "left" if i == 0 else "right"}">{ "<b>" + c + "</b>" if i == 0 else c }</td>'
            for i, c in enumerate(r)
        ) + '</tr>'
        for r in rows
    )
    return f'<table cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-family:Calibri,Arial,sans-serif;font-size:10.5pt;margin:0 0 8px"><tr>{th}</tr>{trs}</table>'
