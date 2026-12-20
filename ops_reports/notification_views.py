"""
Alert email choices and the cheap "anything new?" check the Live board polls.

GET  /reports/api/notifications/   -> this person's email choices, and what they can choose from
POST /reports/api/notifications/   -> save {email_enabled, categories, campuses, minimum_level}
POST /reports/api/alerts/read/     -> mark alerts as read for this person {keys}
GET  /reports/api/updates/         -> {latest_trip_id, latest_trip_at, pending_trips, pending_accounts} for the Live board and sidebar badges
"""
import json

from django.contrib.auth.decorators import login_required
from django.db.models import Max
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from cashier.models import Campus, Cashier

from .alert_feed import (
    CATEGORIES, CATEGORY_CODES, LEVEL_CHOICES, build_server_alerts, campus_label, delivery_key, mark_alerts_read, person_may_receive, read_alert_keys,
)
from .models import NotificationPreference
from .views import _allowed, _restrict_campus
from .teams_alerts import LEVEL_NAMES
from .models import TeamsAlertSetting


def preference_to_dict(user, preference):
    teams = TeamsAlertSetting.objects.filter(pk=TeamsAlertSetting.SINGLE_ROW_ID).first()
    return {
        "email": user.email, "email_enabled": preference.email_enabled, "categories": preference.categories,
        "campuses": preference.campuses, "minimum_level": preference.minimum_level,
        "available_categories": CATEGORIES, "available_campuses": [campus_label(campus.name) for campus in Campus.objects.order_by("name")],
        "levels": [{"code": code, "label": LEVEL_NAMES[code]} for code in reversed(LEVEL_CHOICES)],
        "teams_channel_on": bool(teams and teams.is_enabled and teams.webhook_url),
    }


@login_required(login_url="login-cargo")
@require_http_methods(["GET", "POST"])
def notification_preferences_api(request):
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    preference, _created = NotificationPreference.objects.get_or_create(user=request.user)
    if request.method == "POST":
        try:
            body = json.loads(request.body or b"{}")
        except ValueError:
            body = None
        if not isinstance(body, dict):
            return JsonResponse({"error": "Send your choices as JSON."}, status=400)
        if "email_enabled" in body:
            if not isinstance(body["email_enabled"], bool):
                return JsonResponse({"error": "email_enabled must be true or false."}, status=400)
            if body["email_enabled"] and not request.user.email:
                return JsonResponse({"error": "Your account has no email address."}, status=400)
            preference.email_enabled = body["email_enabled"]
        if "categories" in body:
            chosen = body["categories"]
            if not isinstance(chosen, list) or any(category_code not in CATEGORY_CODES for category_code in chosen):
                return JsonResponse({"error": "Unknown alert type."}, status=400)
            preference.categories = chosen
        if "campuses" in body:
            known = {campus_label(campus.name) for campus in Campus.objects.all()}
            chosen = body["campuses"]
            if not isinstance(chosen, list) or any(campus_name not in known for campus_name in chosen):
                return JsonResponse({"error": "Unknown campus."}, status=400)
            preference.campuses = chosen
        if "minimum_level" in body:
            if body["minimum_level"] not in LEVEL_CHOICES:
                return JsonResponse({"error": "Unknown level."}, status=400)
            preference.minimum_level = body["minimum_level"]
        preference.save()
    return JsonResponse(preference_to_dict(request.user, preference))


@login_required(login_url="login-cargo")
@require_GET
def updates_api(request):
    """Small and fast (two aggregate queries) so the Live board can ask every 30 seconds without loading the full records."""
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    today = timezone.localdate()
    trips = _restrict_campus(Cashier.objects.filter(date=today, approved_by__isnull=False, time_arrived__isnull=False), request.user)
    newest = trips.aggregate(latest_id=Max("id"), latest_at=Max("time_arrived"))
    pending = _restrict_campus(Cashier.objects.filter(approved_by__isnull=True, rejected=False), request.user).count()
    return JsonResponse({
        "latest_trip_id": newest["latest_id"] or 0,
        "latest_trip_at": timezone.localtime(newest["latest_at"]).strftime("%Y-%m-%dT%H:%M") if newest["latest_at"] else "",
        "trips_today": trips.count(),
        "pending_trips": pending,
    })


@login_required(login_url="login-cargo")
@require_GET
def alert_feed_api(request):
    """The alerts that are true right now for this person (pending approvals per campus, open issues), for the Alerts page and its badge."""
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    today = timezone.localdate()
    alerts = [
        {**alert, "view": "issues" if alert["category"] == "issues" else "approvals", "key": delivery_key(alert, today)}
        for alert in build_server_alerts(today) if person_may_receive(request.user, alert)
    ]
    return JsonResponse({"alerts": alerts, "categories": CATEGORIES, "read_keys": read_alert_keys(request.user)})


@login_required(login_url="login-cargo")
@require_http_methods(["POST"])
def alerts_read_api(request):
    """Mark alerts as read for this person only: {"keys": [...]}. Answers every key they have marked lately."""
    if not _allowed(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return JsonResponse({"error": "Send JSON."}, status=400)
    keys = body.get("keys") if isinstance(body, dict) else None
    if not isinstance(keys, list):
        return JsonResponse({"error": "Send the alert keys as a list."}, status=400)
    mark_alerts_read(request.user, keys)
    return JsonResponse({"read_keys": read_alert_keys(request.user)})
