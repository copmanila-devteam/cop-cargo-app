"""
System Admin pages: Audit log, System health, Backups.

GET  /reports/api/audit/             -> the newest audit entries {rows, total, truncated}
GET  /reports/api/health/            -> list of checks {checks: [{check, status, last_run, detail}]}
GET  /reports/api/server-logs/       -> newest lines of an Apache log {lines, file, updated, error} (?log=error|access&lines=100|200|500)
GET  /reports/api/backups/           -> backups on the server, newest first
POST /reports/api/backups/           -> take a backup now
POST /reports/api/backups/restore/   -> restore one {id, confirm}; confirm must be the exact file name
GET  /reports/api/maintenance/       -> the maintenance switch {is_enabled, message, expected_back, ...}
POST /reports/api/maintenance/       -> change it {is_enabled, message, expected_back}; superuser only

Every endpoint is for the System Admin only and answers "setup_needed" (not a 500) until the ops_reports
migration has been run.
"""
import json
import os
import shutil
from datetime import datetime, timedelta, timezone as python_timezone

from django.contrib.auth.decorators import login_required
from django.conf import settings
from django.db import OperationalError, ProgrammingError, connection
from django.core.mail import EmailMessage
from django.db.migrations.executor import MigrationExecutor
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from Account.brevo_email import BrevoEmailBackend, BrevoEmailError

from .audit import record_audit
from .audit_display import AuditDescriber
from .reauth import require_recent_reauth
from .brevo_key import LONGEST_KEY, brevo_api_key, brevo_key_status, save_brevo_key
from .backup_tools import STATUS_MISSING, BackupError, BACKUP_FOLDER, backup_kind_of, backup_path_for, make_database_backup, restore_sqlite_backup, sync_backup_records, screenshot_archive_for
from .issues_views import local_time_text, person_name
from .models import AuditLog, Backup, LoginAttempt, MaintenanceSetting
from .maintenance import current_maintenance_state
from .server_logs import read_last_lines, requested_line_count
from .permissions import has_permission
from .views import _can_list_users

AUDIT_MAX_ROWS = 1000  # newest entries sent to the page
BACKUP_FRESH_DAYS = 3  # a newer backup than this is healthy
BACKUP_STALE_DAYS = 14  # older than this is a failure
FAILED_SIGN_INS_WARNING = 10  # failed sign-ins in 24 hours that deserve a look
LOW_DISK_BYTES = 1024 ** 3  # warn under 1 GB free where the backups are kept
SETUP_MESSAGE = "The database update for this page has not been run yet. Run: python manage.py migrate ops_reports"
TABLE_ERRORS = (OperationalError, ProgrammingError)


def system_admin_only(view=None, *, permission=None):
    """
    Login, the right permission and a friendly answer when the ops_reports tables are not migrated yet.
    Used bare it keeps the old rule (System Admin only); `@system_admin_only(permission="manage_backups")` follows the
    permission matrix instead (the System Admin account always has the system permissions).
    """
    if view is None:
        return lambda view_to_guard: system_admin_only(view_to_guard, permission=permission)

    @login_required(login_url="login-cargo")
    def guarded(request, *args, **kwargs):
        allowed = has_permission(request.user, permission) if permission else _can_list_users(request.user)
        if not allowed:
            return JsonResponse({"error": "You are not allowed to open this page."}, status=403)
        try:
            return view(request, *args, **kwargs)
        except TABLE_ERRORS:
            return JsonResponse({"setup_needed": True, "message": SETUP_MESSAGE})
    guarded.__name__ = view.__name__
    guarded.__doc__ = view.__doc__
    return guarded


def readable_size(byte_count) -> str:
    size = float(byte_count or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024


def read_json_body(request) -> dict:
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


# ---------- Audit log ----------

def audit_entry_to_dict(entry, describer) -> dict:
    return {
        "id": entry.id, "when": local_time_text(entry.created_at), "who": describer.actor_label(entry),
        "action": describer.action(entry), "record": describer.record(entry),
        "old_value": describer.values(entry.old_value), "new_value": describer.values(entry.new_value),
    }


@system_admin_only(permission="view_audit")
@require_GET
def audit_api(request):
    """The newest AUDIT_MAX_ROWS entries; the page searches, sorts and pages them in the browser like every other table."""
    total = AuditLog.objects.count()
    entries = list(AuditLog.objects.all()[:AUDIT_MAX_ROWS])
    describer = AuditDescriber(entries)
    rows = [audit_entry_to_dict(entry, describer) for entry in entries]
    return JsonResponse({"rows": rows, "total": total, "truncated": total > AUDIT_MAX_ROWS})


# ---------- System health ----------

def health_check(name, status, detail, checked_at) -> dict:
    return {"check": name, "status": status, "last_run": local_time_text(checked_at), "detail": detail}


def check_database(now):
    started = timezone.now()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as problem:
        return health_check("Database", "fail", f"Cannot reach the database: {problem}", now)
    milliseconds = (timezone.now() - started).total_seconds() * 1000
    return health_check("Database", "ok", f"Reachable, answered in {milliseconds:.0f} ms.", now)


def check_migrations(now):
    executor = MigrationExecutor(connection)
    waiting = [f"{migration.app_label}.{migration.name}" for migration, _backwards in executor.migration_plan(executor.loader.graph.leaf_nodes())]
    if waiting:
        return health_check("Database updates", "warn", f"{len(waiting)} migration(s) not applied: {', '.join(waiting[:5])}", now)
    return health_check("Database updates", "ok", "Every migration is applied.", now)


def check_latest_backup(now):
    try:
        sync_backup_records()
    except Exception:
        pass  # a read-only folder must not hide the rest of the page; the last listing is still shown
    latest = Backup.objects.exclude(status=STATUS_MISSING).order_by("-taken_at").first()
    if latest is None:
        return health_check("Latest backup", "fail", "No backup has been taken yet. Use Back up now on the Backups page.", now)
    age = now - latest.taken_at
    detail = f"{latest.file}, taken {local_time_text(latest.taken_at)} ({age.days} day(s) ago)."
    if age <= timedelta(days=BACKUP_FRESH_DAYS):
        return health_check("Latest backup", "ok", detail, now)
    return health_check("Latest backup", "fail" if age > timedelta(days=BACKUP_STALE_DAYS) else "warn", detail, now)


def check_sign_ins(now):
    since = now - timedelta(hours=24)
    failed = LoginAttempt.objects.filter(at__gte=since, success=False).count()
    succeeded = LoginAttempt.objects.filter(at__gte=since, success=True).count()
    detail = f"{failed} failed and {succeeded} successful sign-in(s) in the last 24 hours."
    return health_check("Sign-ins (24 hours)", "warn" if failed >= FAILED_SIGN_INS_WARNING else "ok", detail, now)


def check_disk_space(now):
    folder = BACKUP_FOLDER if BACKUP_FOLDER.exists() else BACKUP_FOLDER.parent
    free_bytes = shutil.disk_usage(folder).free
    return health_check("Disk space", "warn" if free_bytes < LOW_DISK_BYTES else "ok", f"{readable_size(free_bytes)} free where backups are kept.", now)


def check_maintenance(now):
    enabled = current_maintenance_state()["enabled"]
    return health_check("Maintenance mode", "warn" if enabled else "ok", "ON: everyone except the System Admin sees the maintenance page." if enabled else "Off.", now)


@system_admin_only(permission="view_audit")
@require_GET
def health_api(request):
    now = timezone.now()
    checks = [check_database(now), check_migrations(now), check_latest_backup(now), check_sign_ins(now), check_disk_space(now), check_maintenance(now)]
    return JsonResponse({"checks": checks + api_health_rows() + saved_endpoint_rows()})


def api_health_rows():
    """1.24.66: the portal's own APIs, asked as each role."""
    from .api_checks import api_health_rows as rows_of_each_api
    # the response time is for the history; the health table has its four columns
    return [{column: value for column, value in row.items() if column != "response_ms"} for row in rows_of_each_api()]


def saved_endpoint_rows():
    """1.24.54: the last result of each endpoint check. Empty until the database update for it has run."""
    from .endpoint_checks import endpoint_health_rows
    try:
        return endpoint_health_rows()
    except TABLE_ERRORS:
        return []


@system_admin_only(permission="view_audit")
@require_POST
def run_endpoint_checks_api(request):
    """Check every endpoint now, then answer with the whole health list."""
    from .endpoint_checks import run_endpoint_checks
    try:
        checked_count = run_endpoint_checks(force=True)
    except TABLE_ERRORS:
        return JsonResponse({"error": "Run the database update first (migrate), then try again."}, status=400)
    record_audit("run_endpoint_checks", "EndpointCheck", "", None, {"checked": checked_count})
    now = timezone.now()
    checks = [check_database(now), check_migrations(now), check_latest_backup(now), check_sign_ins(now), check_disk_space(now), check_maintenance(now)]
    return JsonResponse({"checks": checks + api_health_rows() + saved_endpoint_rows(), "message": f"Checked {checked_count} endpoint{'' if checked_count == 1 else 's'}."})


@login_required(login_url="login-cargo")
@require_POST
def export_log_api(request):
    """Operations Intelligence builds its Excel export in the browser, so it tells the portal here that a file was made."""
    from .audit import record_export

    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        body = {}
    body = body if isinstance(body, dict) else {}
    row_count = body.get("rows")
    record_export(request.user, body.get("file"), "Operations Intelligence", row_count if isinstance(row_count, int) and row_count >= 0 else None)
    return JsonResponse({"ok": True})


@system_admin_only(permission="view_audit")
@require_GET
def sign_ins_api(request):
    """Sign-in analytics: one row per account and the newest tries. Follows the audit log permission, because it shows addresses and devices."""
    from .sign_in_analytics import LATEST_TRIES_SHOWN, RECENT_DAYS, SIGN_INS_KEPT_DAYS, latest_tries, people_rows, sign_in_graph

    return JsonResponse({"people": people_rows(), "latest": latest_tries(), "graph": sign_in_graph(), "kept_days": SIGN_INS_KEPT_DAYS, "recent_days": RECENT_DAYS, "latest_limit": LATEST_TRIES_SHOWN})


# ---------- Server logs ----------

@system_admin_only(permission="view_audit")
@require_GET
def server_logs_api(request):
    """The newest lines of the Apache error or access log. Reads the file only; nothing is saved to the database."""
    log_name = request.GET.get("log", "error")
    if log_name not in settings.APACHE_LOG_FILES:
        return JsonResponse({"error": "Unknown log."}, status=400)
    line_count = requested_line_count(request.GET.get("lines"))
    log_path = settings.APACHE_LOG_FILES[log_name]
    file_name = os.path.basename(log_path)
    try:
        lines = read_last_lines(log_path, line_count)
        updated = local_time_text(datetime.fromtimestamp(os.path.getmtime(log_path), tz=python_timezone.utc))
    except OSError as problem:
        return JsonResponse({"log": log_name, "file": file_name, "lines": [], "updated": "", "line_count": line_count,
                             "error": f"Cannot read this log: {problem.strerror or problem}"})
    return JsonResponse({"log": log_name, "file": file_name, "lines": lines, "updated": updated, "line_count": line_count, "error": ""})


# ---------- Backups ----------

def backup_to_dict(backup) -> dict:
    return {"id": backup.id, "file": backup.file, "taken": local_time_text(backup.taken_at), "size": readable_size(backup.size),
            "type": backup_kind_of(backup.file), "status": backup.status, "restorable": backup.status != STATUS_MISSING and backup.file.endswith(".sqlite3")}


def backups_payload() -> dict:
    sync_backup_records()
    return {"backups": [backup_to_dict(backup) for backup in Backup.objects.all()]}


@system_admin_only(permission="manage_backups")
@require_http_methods(["GET", "POST"])
def backups_api(request):
    if request.method == "POST":
        try:
            backup_file = make_database_backup("manual")
        except BackupError as problem:
            return JsonResponse({"error": str(problem)}, status=400)
        record_audit("backup_now", "Backup", backup_file.name, None, {"file": backup_file.name})
        screenshots_file = screenshot_archive_for(backup_file)
        screenshots_note = f" Issue screenshots saved as {screenshots_file.name}." if screenshots_file is not None and screenshots_file.is_file() else ""
        return JsonResponse({**backups_payload(), "message": f"Backup {backup_file.name} created.{screenshots_note}"})
    return JsonResponse(backups_payload())


@system_admin_only(permission="manage_backups")
@require_POST
def restore_backup_api(request):
    body = read_json_body(request)
    backup = Backup.objects.filter(pk=body.get("id")).first() if str(body.get("id", "")).isdigit() else None
    if backup is None:
        return JsonResponse({"error": "Choose a backup from the list."}, status=400)
    if body.get("confirm") != backup.file:
        return JsonResponse({"error": "Type the backup file name exactly to confirm the restore."}, status=400)
    try:
        safety_backup = restore_sqlite_backup(backup_path_for(backup))
    except BackupError as problem:
        return JsonResponse({"error": str(problem)}, status=400)
    record_audit("restore_backup", "Backup", backup.file, None, {"file": backup.file, "safety_backup": safety_backup.name})
    try:
        backups = backups_payload()
    except TABLE_ERRORS:  # the restored copy is older than the Backup table; the restore itself succeeded
        backups = {"backups": []}
    return JsonResponse({**backups, "message": f"Restored {backup.file}. The state before the restore was saved as {safety_backup.name}."})


# ---------- Maintenance mode ----------

MAX_MAINTENANCE_MESSAGE_LENGTH = 500
MAX_EXPECTED_BACK_LENGTH = MaintenanceSetting._meta.get_field("expected_back").max_length


def maintenance_to_dict(user) -> dict:
    row = MaintenanceSetting.objects.filter(pk=MaintenanceSetting.SINGLE_ROW_ID).first()
    return {
        "is_enabled": bool(row and row.is_enabled), "message": row.message if row else "", "expected_back": row.expected_back if row else "",
        "updated_at": local_time_text(row.updated_at) if row else "", "updated_by": person_name(row.updated_by) if row else "",
        # Only the System Admin (superuser) is let through while maintenance is on, so only they may switch it: anyone else would lock themselves out.
        "can_change": user.is_superuser,
        "forced_by_settings_file": bool(getattr(settings, "MAINTENANCE_MODE", False)),
    }


@system_admin_only(permission="manage_alerts")
@require_http_methods(["GET", "POST"])
def maintenance_api(request):
    if request.method == "GET":
        return JsonResponse(maintenance_to_dict(request.user))
    if not request.user.is_superuser:
        return JsonResponse({"error": "Only the System Admin (superuser) can switch maintenance mode."}, status=403)
    body = read_json_body(request)
    message = str(body.get("message", "")).strip()
    expected_back = str(body.get("expected_back", "")).strip()
    if not isinstance(body.get("is_enabled"), bool):
        return JsonResponse({"error": "Say whether maintenance mode is on or off."}, status=400)
    if len(message) > MAX_MAINTENANCE_MESSAGE_LENGTH or len(expected_back) > MAX_EXPECTED_BACK_LENGTH:
        return JsonResponse({"error": f"Keep the message under {MAX_MAINTENANCE_MESSAGE_LENGTH} characters and the expected time under {MAX_EXPECTED_BACK_LENGTH}."}, status=400)
    before = maintenance_to_dict(request.user)
    setting, _created = MaintenanceSetting.objects.get_or_create(pk=MaintenanceSetting.SINGLE_ROW_ID)
    setting.is_enabled, setting.message, setting.expected_back, setting.updated_by = body["is_enabled"], message, expected_back, request.user
    setting.save()
    record_audit("update_maintenance", "MaintenanceSetting", setting.pk, {"is_enabled": before["is_enabled"]}, {"is_enabled": setting.is_enabled, "message": message, "expected_back": expected_back})
    return JsonResponse(maintenance_to_dict(request.user))


@system_admin_only(permission="view_audit")
@require_GET
def api_history_api(request):
    """1.24.69: run the API checks when they are due, then answer with their recent history."""
    from .api_checks import ALLOWED_SECONDS, api_history, run_api_checks_if_due

    try:
        every_seconds = int(request.GET.get("seconds", ALLOWED_SECONDS[0]))
    except ValueError:
        every_seconds = ALLOWED_SECONDS[0]
    if every_seconds not in ALLOWED_SECONDS:
        every_seconds = ALLOWED_SECONDS[0]
    try:
        run_api_checks_if_due(every_seconds)
        return JsonResponse({"history": api_history()})
    except TABLE_ERRORS:
        return JsonResponse({"error": "Run the database update first (migrate), then try again."}, status=400)


def server_settings_answer(user):
    from .server_settings import EDITABLE_SETTINGS, saved_values, setting_value

    saved = saved_values()
    return {"can_change": user.is_superuser, "brevo": brevo_key_status() if user.is_superuser else None, "settings": [
        {"key": key, "label": label, "help": help_text, "kind": kind, "value": str(setting_value(key)),
         "server_value": str(getattr(settings, key)), "is_changed": key in saved}
        for key, (label, help_text, kind, _read) in EDITABLE_SETTINGS.items()]}


@system_admin_only
@require_POST
@require_recent_reauth
def brevo_key_api(request):
    """1.24.73: the System Admin saves {api_key} after re-entering their password; empty text returns to .env."""
    if not request.user.is_superuser:
        return JsonResponse({"error": "Only the System Admin (superuser) can change the Brevo key."}, status=403)
    body = read_json_body(request) or {}
    new_key = str(body.get("api_key") or "").strip()
    if new_key and (len(new_key) > LONGEST_KEY or not new_key.isascii() or not new_key.isprintable() or " " in new_key):
        return JsonResponse({"error": "That does not look like a Brevo API key."}, status=400)
    save_brevo_key(new_key, request.user)
    record_audit("update_brevo_key" if new_key else "remove_brevo_key", "ServerSetting", "BREVO_API_KEY", None, None)
    return JsonResponse(server_settings_answer(request.user))


@system_admin_only
@require_POST
def brevo_test_api(request):
    """1.24.73: sends one test email to the signed-in System Admin and reports what Brevo answered."""
    if not request.user.is_superuser:
        return JsonResponse({"error": "Only the System Admin (superuser) can send the test email."}, status=403)
    if not brevo_api_key():
        return JsonResponse({"error": "No Brevo key is set."}, status=400)
    if not request.user.email:
        return JsonResponse({"error": "Your account has no email address to send the test to."}, status=400)
    test_email = EmailMessage("CarGO test email", "This test confirms that CarGO can send email through Brevo.",
                              settings.DEFAULT_FROM_EMAIL, [request.user.email])
    try:
        BrevoEmailBackend().send_one_message(test_email)
    except BrevoEmailError as error:
        return JsonResponse({"error": str(error)[:400]}, status=502)
    record_audit("send_test_email", "ServerSetting", "BREVO_API_KEY", None, {"to": request.user.email})
    return JsonResponse({"sent_to": request.user.email})


@system_admin_only
@require_http_methods(["GET", "POST"])
def server_settings_api(request):
    """1.24.72: read the changeable .env values; the System Admin saves {values: {KEY: text}}. Empty text returns to .env."""
    from .models import ServerSetting
    from .server_settings import EDITABLE_SETTINGS

    try:
        if request.method == "GET":
            return JsonResponse(server_settings_answer(request.user))
        if not request.user.is_superuser:
            return JsonResponse({"error": "Only the System Admin (superuser) can change server settings."}, status=403)
        values = read_json_body(request).get("values")
        if not isinstance(values, dict) or not values:
            return JsonResponse({"error": "Nothing to save."}, status=400)
        checked = {}
        for key, typed in values.items():
            if key not in EDITABLE_SETTINGS:
                return JsonResponse({"error": f"{key} cannot be changed here."}, status=400)
            label, _help, _kind, read = EDITABLE_SETTINGS[key]
            text = str(typed).strip()
            if text:
                try:
                    read(text)
                except ValueError as error:
                    return JsonResponse({"error": f"{label}: {error}"}, status=400)
            checked[key] = text[:300]
        before = {setting.key: setting.value for setting in ServerSetting.objects.filter(key__in=checked)}
        for key, text in checked.items():
            if text:
                ServerSetting.objects.update_or_create(key=key, defaults={"value": text, "updated_by": request.user})
            else:
                ServerSetting.objects.filter(key=key).delete()
        record_audit("update_server_settings", "ServerSetting", "", before, checked)
        return JsonResponse(server_settings_answer(request.user))
    except TABLE_ERRORS:
        return JsonResponse({"error": "Run the database update first (migrate), then try again."}, status=400)
