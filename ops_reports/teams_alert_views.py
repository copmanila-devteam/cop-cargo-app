"""
Teams alerts: the System Admin keeps the Teams webhook here and sends the Alerts page's alerts to a Teams channel.

GET  /reports/api/alerts/teams/        -> the settings (the webhook link itself is never sent back, only where it points)
POST /reports/api/alerts/teams/        -> save {is_enabled, webhook_url, minimum_level, send_times}; send only what changes
POST /reports/api/alerts/teams/test/   -> post a short test message to the channel
POST /reports/api/alerts/teams/send/   -> post the alerts shown on the Alerts page {alerts: [{level, title, detail}], data_date}
"""
import json

from .audit import record_audit

from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from .permissions import has_permission
from .models import TeamsAlertSetting
from .teams_alerts import (
    MAX_ALERTS_PER_MESSAGE, clean_send_times, alerts_at_or_above, build_alert_message, build_test_message, mask_webhook_url,
    post_to_teams, validate_teams_webhook_url,
)

TEAMS_ALERT_MANAGER_TYPES = {"ADMIN"}  # System Admin (superuser) is always allowed as well
LEVEL_CODES = [code for code, _label in TeamsAlertSetting.LEVELS]
ALERTS_PAGE_PATH = "/reports/alerts/"


def can_manage_teams_alerts(user) -> bool:
    return has_permission(user, "manage_alerts")


def current_setting_or_none():
    """The settings row, or None while the database update (migration 0003) has not been run yet."""
    try:
        return TeamsAlertSetting.current()
    except DatabaseError:
        return None


def database_update_needed_response() -> JsonResponse:
    return JsonResponse({"error": "Teams alerts need a database update first. Ask the developer to run: python manage.py migrate"}, status=503)


def local_time_text(moment) -> str:
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M") if moment else ""


def setting_to_dict(setting) -> dict:
    return {
        "is_enabled": setting.is_enabled,
        "is_configured": setting.is_configured,
        "webhook_preview": mask_webhook_url(setting.webhook_url),
        "minimum_level": setting.minimum_level,
        "send_times": clean_send_times(setting.send_times),
        "levels": [{"code": code, "label": label} for code, label in TeamsAlertSetting.LEVELS],
        "last_sent_at": local_time_text(setting.last_sent_at),
        "last_result": setting.last_result,
        "updated_at": local_time_text(setting.updated_at),
    }


def read_json_body(request):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def save_settings(request, setting):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the settings as JSON."}, status=400)
    if "webhook_url" in body:
        new_webhook_url = str(body["webhook_url"] or "").strip()
        try:
            validate_teams_webhook_url(new_webhook_url)
        except ValidationError as error:
            return JsonResponse({"error": error.messages[0]}, status=400)
        setting.webhook_url = new_webhook_url
    if "minimum_level" in body:
        if body["minimum_level"] not in LEVEL_CODES:
            return JsonResponse({"error": "That level does not exist."}, status=400)
        setting.minimum_level = body["minimum_level"]
    if "send_times" in body:
        try:
            setting.send_times = ",".join(clean_send_times(body["send_times"]))
        except ValidationError as error:
            return JsonResponse({"error": error.messages[0]}, status=400)
    if "is_enabled" in body:
        if not isinstance(body["is_enabled"], bool):
            return JsonResponse({"error": "is_enabled must be true or false."}, status=400)
        setting.is_enabled = body["is_enabled"]
    if setting.is_enabled and not setting.is_configured:
        return JsonResponse({"error": "Paste the Teams webhook link before turning Teams alerts on."}, status=400)
    setting.updated_by = request.user
    setting.save()
    return None


@login_required(login_url="login-cargo")
@require_http_methods(["GET", "POST"])
def teams_alert_settings_api(request):
    if not can_manage_teams_alerts(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    setting = current_setting_or_none()
    if setting is None:
        return database_update_needed_response()
    if request.method == "POST":
        error_response = save_settings(request, setting)
        if error_response is not None:
            return error_response
    return JsonResponse(setting_to_dict(setting))


def remember_send_result(setting, result):
    """Keep the last outcome on the settings page so the System Admin can see whether Teams is working."""
    setting.last_result = result.message[:200]
    if result.is_ok:
        setting.last_sent_at = timezone.now()
    setting.save(update_fields=["last_result", "last_sent_at", "updated_at"])


def send_message(request, setting, payload) -> JsonResponse:
    result = post_to_teams(setting.webhook_url, payload)
    remember_send_result(setting, result)
    return JsonResponse({"ok": result.is_ok, "message": result.message, "settings": setting_to_dict(setting)}, status=200 if result.is_ok else 502)


@login_required(login_url="login-cargo")
@require_POST
def teams_alert_test_api(request):
    if not can_manage_teams_alerts(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    setting = current_setting_or_none()
    if setting is None:
        return database_update_needed_response()
    if not setting.is_configured:
        return JsonResponse({"error": "Save the Teams webhook link first."}, status=400)
    sender_name = (request.user.get_full_name() or "").strip() or request.user.email
    response = send_message(request, setting, build_test_message(sender_name, request.build_absolute_uri(ALERTS_PAGE_PATH)))
    record_audit("send_teams_test", "TeamsAlertSetting", setting.pk, None, {"ok": response.status_code == 200})
    return response


def clean_alerts(raw_alerts):
    """The alerts from the browser as plain {level, title, detail} dicts, or None when the list is malformed."""
    if not isinstance(raw_alerts, list):
        return None
    cleaned = []
    for raw_alert in raw_alerts:
        if not isinstance(raw_alert, dict):
            return None
        cleaned.append({key: str(raw_alert.get(key) or "") for key in ("level", "title", "detail")})
    return cleaned


@login_required(login_url="login-cargo")
@require_POST
def teams_alert_send_api(request):
    if not can_manage_teams_alerts(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    setting = current_setting_or_none()
    if setting is None:
        return database_update_needed_response()
    if not (setting.is_enabled and setting.is_configured):
        return JsonResponse({"error": "Teams alerts are turned off. Turn them on and save the webhook link first."}, status=400)
    body = read_json_body(request)
    alerts = clean_alerts((body or {}).get("alerts"))
    if alerts is None:
        return JsonResponse({"error": "Send the alerts as a list."}, status=400)
    alerts_to_send = alerts_at_or_above(alerts, setting.minimum_level)
    if not alerts_to_send:
        return JsonResponse({"ok": True, "sent": 0, "message": "Nothing to send: no alert reaches the minimum level.", "settings": setting_to_dict(setting)})
    data_date = str(body.get("data_date") or "")[:10]
    response = send_message(request, setting, build_alert_message(alerts_to_send, data_date, request.build_absolute_uri(ALERTS_PAGE_PATH)))
    sent_count = min(len(alerts_to_send), MAX_ALERTS_PER_MESSAGE) if response.status_code == 200 else 0
    record_audit("send_teams_alerts", "TeamsAlertSetting", setting.pk, None, {"sent": sent_count, "data_date": data_date})
    response_body = json.loads(response.content)
    response_body["sent"] = sent_count
    return JsonResponse(response_body, status=response.status_code)
