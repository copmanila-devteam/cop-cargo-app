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
from cashier.access import role_views_for
from cashier.voucher_visibility import visible_voucher_code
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
from cashier.access import access_denied_page
from cashier.models import CargoDetails, Cashier, Matrix, RemarksList

from .server_settings import setting_value
from .data_cache import RECORDS_CACHE_SECONDS, cache_key, viewer_scope_key
from .insights import build_insights
from .permissions import PERMISSION_BY_CODE, has_permission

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
    "alerts", "reconcile", "roster", "liveboard", "issues", "fares", "audit", "health", "signins", "backups", "manage", "reportissue", "serverlogs",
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
    bookings = (
        Cashier.objects
        .select_related("leader", "start_location", "campus", "service_schedule__campus", "vehicle", "subsidy_type", "event")
        .prefetch_related("images", "voucher_set")
        .filter(date__gte=start, date__lte=end, approved_by__isnull=False)
        .order_by("-time_arrived")
    )
    return _restrict_campus(bookings, user)


def _restrict_campus(bookings, user):
    """Pastor and Cashier only see their designated campus. Other users outside Campus Main
    (and not Admin/Management/Accounting) only see their own campus too."""
    campus = getattr(user, "campus", None)
    if user.is_superuser or getattr(user, "type", None) in ALL_CAMPUS_TYPES or campus is None:
        return bookings
    if getattr(user, "type", None) in CAMPUS_LOCKED_TYPES or campus.name != "Campus Main":
        bookings = bookings.filter(campus=campus)
    return bookings


def _leader_name(leader):
    """First and last name of the leader who booked, their email when no name is saved, "" when the account is gone."""
    if leader is None:
        return ""
    return f"{leader.first_name or ''} {leader.last_name or ''}".strip() or leader.email


def approvals_queue(user, start, end):
    """Bookings not approved yet: pending (awaiting a decision) or rejected, with the leader who booked each one."""
    bookings = _restrict_campus(
        Cashier.objects
        .select_related("campus", "service_schedule", "leader")
        .filter(date__gte=start, date__lte=end, approved_by__isnull=True),
        user,
    )
    items = []
    for pending_booking in bookings:
        day, time = _service_parts(pending_booking)
        when = timezone.localtime(pending_booking.time_arrived).date() if pending_booking.time_arrived else pending_booking.date
        items.append({
            "date": when.isoformat(),
            "campus": (pending_booking.campus.name if pending_booking.campus else "").removeprefix("Campus ").strip(),
            "service_day": day,
            "service_time": time,
            "status": "rejected" if pending_booking.rejected else "pending",
            "leader": _leader_name(pending_booking.leader),
        })
    return items


def _service_parts(cashier):
    """"Campus Main | Sunday | 03:00 PM" -> ("Sunday", "03:00 PM"), same text as the export."""
    schedule = cashier.service_schedule
    if not schedule:
        return "", ""
    return schedule.get_days_display(), schedule.time.strftime("%I:%M %p")


ROLE_REMARK_TYPES = ("PTR", "FI", "ACNT")  # Pastor, Finance (cashier), Accountant


def role_remarks_for(cashier_ids):
    """Latest remark per role for many cashiers in one query (same rule as cashier.remarks_views.get_role_remarks)."""
    out = {}
    entries = (
        RemarksList.objects.filter(cashier_id__in=cashier_ids, user__isnull=False, user__type__in=ROLE_REMARK_TYPES)
        .select_related("user")
        .order_by("timestamp")
    )
    for remark in entries:  # ascending, so the latest remark of each role wins
        remark_author = remark.user
        out.setdefault(remark.cashier_id, {})[remark_author.type] = {
            "text": remark.description,
            "by": f"{remark_author.first_name or ''} {remark_author.last_name or ''}".strip() or remark_author.email,
            "at": timezone.localtime(remark.timestamp).strftime("%Y-%m-%dT%H:%M"),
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
        ({"name": " ".join(name_part for name_part in (attendee.first_name, attendee.middle_name or "", attendee.last_name) if name_part), "cop_id": attendee.cop_id} for attendee in attendees if attendee),
        key=lambda passenger: passenger["name"].lower(),
    )
    return {
        "cashier_id": getattr(cashier, "id", 0) or 0,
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
    cashiers = [cashier for cashier in cashier_queryset(request.user, start, end) if cashier.time_arrived]
    attendees_by_cashier = {}
    details = (
        CargoDetails.objects.filter(cashier_id__in=[cashier.id for cashier in cashiers])
        .select_related("cargo__attendee")
        .order_by("id")
    )
    for cargo_detail in details:
        attendees_by_cashier.setdefault(cargo_detail.cashier_id, []).append(cargo_detail.cargo.attendee if cargo_detail.cargo_id else None)
    remarks_by_cashier = role_remarks_for([cashier.id for cashier in cashiers])
    return [to_record(cashier, attendees_by_cashier.get(cashier.id, []), request, remarks_by_cashier.get(cashier.id)) for cashier in cashiers]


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
    def run_in_thread():
        try:
            work()
        finally:
            connection.close()
    threading.Thread(target=run_in_thread, daemon=True).start()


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
        result = {**result, "insights": [insight for insight in result["insights"] if insight["kind"] not in AMOUNT_INSIGHT_KINDS]}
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
    if has_permission(request.user, "release_vouchers"):
        # Also copies: the cache is shared, and only people who verify have the code withheld.
        records = [{**record, "voucher": visible_voucher_code(record["voucher"], record["completed"], True)} if record.get("voucher") else record for record in records]
    return JsonResponse({"exported_at": today.isoformat(), "records": records, "approvals": cached_data["approvals"], "viewer": {**_viewer(request.user), "it_request_form_url": setting_value("IT_REQUEST_FORM_URL"), "csrf": get_token(request), "logout_url": reverse("logout-cargo")}})


def _hides_amounts(user):
    """Pastors do not see subsidy amounts, unless they were also given voucher releases; the API withholds them."""
    is_pastor = not user.is_superuser and getattr(user, "type", None) == "PTR"
    return is_pastor and not has_permission(user, "release_vouchers")


def _viewer(user):
    """Who is looking, so the app can hide pages this role may not open."""
    return {
        "email": user.email,
        "name": (user.get_full_name() or "").strip() or user.email,
        "type": getattr(user, "type", ""),
        "role": "Admin" if user.is_superuser else dict(UserType.usertype_choices).get(getattr(user, "type", ""), ""),
        "can_settings": _can_list_users(user),
        # What this person may do (see permissions.py); the pages and buttons follow it
        "permissions": [code for code in PERMISSION_BY_CODE if has_permission(user, code)],
        # Pastor and Cashier see their assigned campus where other roles see their role name
        "campus": getattr(getattr(user, "campus", None), "name", "") or "",
        # 1.24.22: the original Pastor and Cashier pages this person may open; two entries mean they can switch between them
        "role_views": role_views_for(user),
    }


@login_required(login_url="login-cargo")
@require_GET
def reports_app(request, view=None):
    """Every page has its own address (/reports/ and /reports/<view>/); each loads the same bundle, which opens that page."""
    if not _allowed(request.user):
        return access_denied_page(request)
    # Pastor and Cashier open on their own records; the overview stays one click away (it carries ?overview=1)
    # Only leader-side accounts (pastor, cashier) land on records; Admin and superusers always open the Operations Intelligence overview
    is_records_landing_account = getattr(request.user, "type", "") in RECORDS_LANDING_TYPES and not request.user.is_superuser
    if view is None and is_records_landing_account and "overview" not in request.GET:
        return redirect("/reports/records/")
    if view is not None and view not in REPORT_VIEWS:
        raise Http404("No such report page")
    return render(request, "ops_reports/index.html")


@login_required(login_url="login-cargo")
@require_GET
def users_api(request):
    """List of portal accounts for User permissions. Accounts are added and changed under Manage data."""
    if not has_permission(request.user, "manage_users"):
        return JsonResponse({"error": "Not allowed"}, status=403)
    viewer = request.user
    role_names = dict(UserType.usertype_choices)
    access = {
        "allowed_types": sorted(ALLOWED_TYPES),
        "user_admin_types": sorted(USER_ADMIN_TYPES),
        "all_campus_types": sorted(ALL_CAMPUS_TYPES),
        "roles": [{"code": code, "name": name} for code, name in UserType.usertype_choices],
    }
    users = []
    for account in UserType.objects.select_related("campus").order_by("type", "first_name", "last_name"):
        users.append({
            "id": account.id,
            "name": f"{account.first_name or ''} {account.last_name or ''}".strip() or account.email,
            "email": account.email,
            "type": account.type,
            "role": "Admin" if account.is_superuser else role_names.get(account.type, account.type),
            "campus": account.campus.name if account.campus else "",
            "active": bool(account.is_active),
            "active_leader": bool(account.is_active_leader),
            "reports_access": account.is_superuser or account.type in ALLOWED_TYPES,
            "all_campuses": account.is_superuser or account.type in ALL_CAMPUS_TYPES or (account.campus is not None and account.campus.name == "Campus Main"),
            "last_login": timezone.localtime(account.last_login).strftime("%Y-%m-%d") if account.last_login else None,
            "admin_url": None,  # accounts are edited under Manage data now
        })
    return JsonResponse({"can_list": True, "me": viewer.email, "access": access, "users": users})


@login_required(login_url="login-cargo")
@require_GET
def fares_api(request):
    """Fare matrix for the Fare matrix page. Since 1.24.44 each fare says whether this person may change it there (own campus only)."""
    from .permissions import can_edit_fare_for_campus

    may_edit_fares = has_permission(request.user, "edit_fares")
    if not may_edit_fares and not has_permission(request.user, "view_fares"):
        return JsonResponse({"error": "Not allowed"}, status=403)
    fares = [
        {"city": fare.city.name if fare.city else "", "campus": fare.campus.name if fare.campus else "",
         "vehicle": str(fare.vehicle) if fare.vehicle else "", "price": float(fare.peso_price),
         "id": fare.pk, "can_edit": may_edit_fares and can_edit_fare_for_campus(request.user, fare.campus)}
        for fare in Matrix.objects.select_related("city", "campus", "vehicle").order_by("campus__name", "city__name")
    ]
    return JsonResponse({"fares": fares, "can_edit": may_edit_fares})
