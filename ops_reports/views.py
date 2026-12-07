"""
CarGo Operations Reports.

GET /reports/                 -> the React app (built into static/ops_reports/ + templates/ops_reports/index.html)
GET /reports/api/records/     -> cashier records as JSON for the app
    ?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD   (default: Jan 1 of this year .. today, Asia/Manila)

The records come from the SAME queryset as the Accountant dashboard's Export button
(cashier.views.AccountingView.post): approved trips only, and users outside Campus Main
see only their own campus, except Accounting, Management and Admin, who see every campus. Keep the two in step so the report and the .xlsx never disagree.
"""
import threading
from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import connection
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

from .data_cache import RECORDS_CACHE_SECONDS, cache_key, viewer_scope_key
from .insights import build_insights

# Roles allowed to open the reports. ACNT = Accountant, FI = Finance, PTR = Pastor,
# ADMIN = Admin, MGMT = Management. Leaders (LE) are sent back to their own landing page.
INSIGHT_WEEKS = 3  # recent window the original recommendation models use (WoW: 3 weeks)
MODEL_HISTORY_WEEKS = 52  # a year of history for the demand, attendance, membership, allocation and data-quality models
INSIGHT_CACHE_SECONDS = 900  # how long the model results count as fresh
INSIGHT_KEEP_SECONDS = 24 * 3600  # an older result is still shown while a new one is worked out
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


# Roles that open on their own records instead of the overview.
RECORDS_LANDING_TYPES = {"PTR", "FI"}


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
        .select_related("leader", "start_location", "campus", "service_schedule__campus", "vehicle", "subsidy_type", "event")
        .prefetch_related("images", "voucher_set")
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


def _first_voucher_code(cashier):
    """The voucher code on a trip, or "" when it has none (also when the object has no voucher relation)."""
    vouchers = getattr(cashier, "voucher_set", None)
    first_voucher = next(iter(vouchers.all()), None) if vouchers is not None else None
    return first_voucher.voucher_code if first_voucher else ""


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
        # Special event name ("" for a regular service), vehicle seats offered, voucher code and the trip's completed flag.
        "event": cashier.event.name if getattr(cashier, "event", None) else "",
        "capacity": int(getattr(cashier, "capacity", 0) or 0),
        "voucher": _first_voucher_code(cashier),
        "completed": bool(getattr(cashier, "completed", False)),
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


def cached_records_and_approvals(request, start, end):
    """Records and the approvals queue for a date range, kept for RECORDS_CACHE_SECONDS per role and campus."""
    records_cache_key = cache_key("ops-records", request.user, request.get_host(), start.isoformat(), end.isoformat())
    cached_data = cache.get(records_cache_key)
    if cached_data is None:
        cached_data = {"records": collect_records(request, start, end), "approvals": approvals_queue(request.user, start, end)}
        cache.set(records_cache_key, cached_data, RECORDS_CACHE_SECONDS)
    return cached_data


def build_insights_for_viewer(request, today):
    """Runs the models (slow: about twenty seconds on a year of history) over the viewer's own records."""
    history = collect_records(request, today - timedelta(weeks=MODEL_HISTORY_WEEKS), today)
    recent_since = (today - timedelta(weeks=INSIGHT_WEEKS)).isoformat()
    recent = [record for record in history if record["arrived_at"][:10] >= recent_since]
    return build_insights(recent, today, history=history, subsidy_budget=getattr(settings, "OPS_REPORTS_SUBSIDY_BUDGET", None))


def start_in_background(work):
    """Runs work on its own thread so the person is not kept waiting; it gives its database connection back at the end."""
    def run():
        try:
            work()
        finally:
            connection.close()
    threading.Thread(target=run, daemon=True).start()


def insights_for_viewer(request, today):
    """
    Model results for the viewer's scope. A result younger than INSIGHT_CACHE_SECONDS is returned as it is. An older one is
    still returned straight away while a new one is worked out in the background, so the page never waits on the models
    except the very first time. Saving trips does not throw the result away, because the models look at weeks of history.
    """
    insights_cache_key = f"ops-insights:{viewer_scope_key(request.user)}:{today.isoformat()}"
    kept = cache.get(insights_cache_key)
    now = timezone.now().timestamp()
    if kept is not None and now - kept["built_at"] <= INSIGHT_CACHE_SECONDS:
        return kept["result"]

    def rebuild():
        fresh_result = build_insights_for_viewer(request, today)
        cache.set(insights_cache_key, {"result": fresh_result, "built_at": timezone.now().timestamp()}, INSIGHT_KEEP_SECONDS)
        return fresh_result

    if kept is None:
        return rebuild()
    if cache.add(f"{insights_cache_key}:rebuilding", True, 120):  # only one background rebuild at a time
        start_in_background(rebuild)
    return kept["result"]


@login_required(login_url="login-cargo")
@require_GET
def insights_api(request):
    """Model-based recommendations over the last INSIGHT_WEEKS weeks, for the viewer's own scope."""
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    today = timezone.localdate()
    result = insights_for_viewer(request, today)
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

    cached_data = cached_records_and_approvals(request, start, end)
    records = cached_data["records"]
    if _hides_amounts(request.user):
        # Copies, so hiding amounts for a Pastor never changes what an Accountant gets from the same cache entry.
        records = [{**record, "subsidy_amount": 0, "amount_released": 0} for record in records]
    return JsonResponse({"exported_at": today.isoformat(), "records": records, "approvals": cached_data["approvals"], "viewer": {**_viewer(request.user), "csrf": get_token(request), "logout_url": reverse("logout-cargo")}})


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
        # Pastor and Cashier see their assigned campus where other roles see their role name
        "campus": getattr(getattr(user, "campus", None), "name", "") or "",
    }


@login_required(login_url="login-cargo")
@require_GET
def reports_app(request, view=None):
    """Every page has its own address (/reports/ and /reports/<view>/); each loads the same bundle, which opens that page."""
    if not _allowed(request.user):
        return redirect(Usertype.get(getattr(request.user, "type", ""), "/"))
    # Pastor and Cashier open on their own records; the overview stays one click away (it carries ?overview=1)
    if view is None and getattr(request.user, "type", "") in RECORDS_LANDING_TYPES and "overview" not in request.GET:
        return redirect("/reports/records/")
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
