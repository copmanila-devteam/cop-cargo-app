"""Post pending approval counts per service to the testbed Teams webhook.

Each service gets two messages when it has pending requests: 15 minutes before it starts and 15 minutes after.
Run as a background process: python manage.py service_alerts  (add --once to check a single time and exit).
"""
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from cashier.models import Cashier, ServiceSchedule
from ops_reports.models import TeamsAlertSetting
from ops_reports.teams_alerts import build_alert_message, post_to_teams

WINDOW = timedelta(minutes=15)
CHECK_EVERY_SECONDS = 60
DAY_CODES = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
STATE_FILE = Path(settings.BASE_DIR) / "service_alerts_state.json"


def _load_sent_keys():
    """Keys of the messages already posted, so each one is sent once. Kept in a small file next to manage.py."""
    try:
        return set(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return set()


def _save_sent_keys(sent_keys):
    # Keep only today's keys so the file stays small
    today_prefix = timezone.localdate().isoformat()
    kept = sorted(key for key in sent_keys if key.startswith(today_prefix))
    STATE_FILE.write_text(json.dumps(kept), encoding="utf-8")


def _pending_count(schedule, day):
    return Cashier.objects.filter(
        date=day, service_schedule=schedule, approved_by__isnull=True, rejected=False,
    ).count()


def _due_phase(now, service_start):
    """'before' or 'after' when now is inside that 15-minute window around the service start, else None."""
    if service_start - WINDOW <= now < service_start:
        return "before"
    if service_start <= now <= service_start + WINDOW:
        return "after"
    return None


def run_once(now=None):
    """Check every service due now and post the pending counts. Returns how many messages were sent."""
    setting = TeamsAlertSetting.objects.filter(pk=TeamsAlertSetting.SINGLE_ROW_ID).first()
    if not setting or not setting.is_enabled or not setting.webhook_url:
        return 0

    now = now or timezone.localtime()
    today = now.date()
    day_code = DAY_CODES[today.weekday()]
    sent_keys = _load_sent_keys()
    sent_count = 0

    for schedule in ServiceSchedule.objects.filter(days=day_code):
        service_start = timezone.make_aware(datetime.combine(today, schedule.time), timezone.get_current_timezone())
        phase = _due_phase(now, service_start)
        if phase is None:
            continue
        key = f"{today.isoformat()}:{schedule.pk}:{phase}"
        if key in sent_keys:
            continue
        pending = _pending_count(schedule, today)
        if pending == 0:
            continue
        label = f"{schedule.campus.name if schedule.campus else 'Unknown campus'} · {schedule.time:%I:%M %p}"
        when = "starts in 15 minutes" if phase == "before" else "started 15 minutes ago"
        alert = {
            "level": "warn",
            "title": f"{pending} pending request{'s' if pending != 1 else ''}: {label}",
            "detail": f"The service {when}. Approve or reject the pending requests in CarGO.",
        }
        payload = build_alert_message([alert], today.isoformat())
        result = post_to_teams(setting.webhook_url, payload)
        sent_keys.add(key)
        sent_count += 1
        setting.last_sent_at = timezone.now()
        setting.last_result = result.message[:200]
        setting.save(update_fields=["last_sent_at", "last_result"])

    _save_sent_keys(sent_keys)
    return sent_count


class Command(BaseCommand):
    help = "Post pending approval counts per service to Teams, 15 minutes before and after each service."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Check once and exit.")

    def handle(self, *args, **options):
        if options["once"]:
            self.stdout.write(f"Sent {run_once()} message(s).")
            return
        self.stdout.write("service_alerts running. Checking every 60 seconds.")
        while True:
            try:
                run_once()
            except Exception as error:  # keep the background process alive; log and retry next tick
                self.stderr.write(f"service_alerts error: {error}")
            time.sleep(CHECK_EVERY_SECONDS)
