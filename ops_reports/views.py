"""
CarGo Operations Reports.

GET /ops-reports/                 -> the React app (built into static/ops_reports/ + templates/ops_reports/index.html)
GET /ops-reports/api/records/     -> cashier records as JSON for the app
    ?start_date=YYYY-MM-DD&end_date=YYYY-MM-DD   (default: Jan 1 of this year .. today, Asia/Manila)

The records come from the SAME queryset as the Accountant dashboard's Export button
(cashier.views.AccountingView.post): approved trips only, and users outside Campus Main
see only their own campus. Keep the two in step so the report and the .xlsx never disagree.
"""
from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.middleware.csrf import get_token
from django.urls import reverse
from django.http import HttpResponseBadRequest, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from Account.auth import Usertype
from Account.models import UserType
from cashier.models import CargoDetails, Cashier, RemarksList

from .insights import build_insights

# Roles allowed to open the reports. ACNT = Accountant, FI = Finance, PTR = Pastor,
# ADMIN = Admin, MGMT = Management. Leaders (LE) are sent back to their own landing page.
INSIGHT_WEEKS = 26  # history the recommendation models learn from
ALLOWED_TYPES = {"ACNT", "FI", "PTR", "ADMIN", "MGMT"}

# Roles that always see every campus (others see all campuses only when assigned to Campus Main).
ALL_CAMPUS_TYPES = {"ADMIN", "MGMT"}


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
    """Users outside Campus Main (and not Admin/Management) only see their own campus."""
    campus = getattr(user, "campus", None)
    if (not user.is_superuser and getattr(user, "type", None) not in ALL_CAMPUS_TYPES
            and campus is not None and campus.name != "Campus Main"):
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
    records = collect_records(request, today - timedelta(weeks=INSIGHT_WEEKS), today)
    return JsonResponse(build_insights(records, today))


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
    return JsonResponse({"exported_at": today.isoformat(), "records": records, "approvals": approvals_queue(request.user, start, end), "viewer": {**_viewer(request.user), "csrf": get_token(request), "logout_url": reverse("logout-cargo")}})


def _viewer(user):
    """Who is looking, so the app can hide pages this role may not open."""
    return {
        "email": user.email,
        "type": getattr(user, "type", ""),
        "role": "Admin" if user.is_superuser else dict(UserType.usertype_choices).get(getattr(user, "type", ""), ""),
        "can_settings": _can_list_users(user),
    }


@login_required(login_url="login-cargo")
@require_GET
def reports_app(request):
    if not _allowed(request.user):
        return redirect(Usertype.get(getattr(request.user, "type", ""), "/"))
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
