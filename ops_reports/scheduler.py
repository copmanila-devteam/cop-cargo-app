"""
Jobs that run by themselves while the site is up:

  every BACKUP_INTERVAL_MINUTES (default 60)   a database backup, kind "hourly"; the newest BACKUP_KEEP_HOURLY (default 72) are kept
  every ALERT_CHECK_MINUTES (default 5)        email and Teams alerts for people who opted in

Several server processes may run this at once, so a backup is guarded by a lock file next to the backups, and an alert
is guarded by the AlertDelivery table. Set OPS_SCHEDULER=0 in the environment to switch the background jobs off (then run
`python manage.py run_scheduled_jobs` from Task Scheduler or cron instead).
"""
import logging
import os
import threading
import time

from django.conf import settings
from django.db import close_old_connections

from .server_settings import setting_value
from .backup_tools import BACKUP_FOLDER, BackupError, make_database_backup, record_backup_file, screenshot_archive_for, sync_backup_records

logger = logging.getLogger(__name__)

BACKUP_KIND = "hourly"
LOCK_FILE_NAME = ".auto_backup.lock"
LOCK_STALE_SECONDS = 10 * 60
_started = False
_start_guard = threading.Lock()


def backup_interval_seconds():
    return max(1, int(setting_value("BACKUP_INTERVAL_MINUTES"))) * 60


def newest_automatic_backup_age_seconds(now=None):
    """Seconds since the newest automatic backup, or None when there is none yet."""
    now = now or time.time()
    if not BACKUP_FOLDER.exists():
        return None
    stamps = [path.stat().st_mtime for path in BACKUP_FOLDER.glob(f"db.{BACKUP_KIND}.*") if path.is_file()]
    return now - max(stamps) if stamps else None


def backup_is_due(now=None):
    age = newest_automatic_backup_age_seconds(now)
    return age is None or age >= backup_interval_seconds()


def prune_automatic_backups():
    keep = max(1, int(setting_value("BACKUP_KEEP_HOURLY")))
    files = sorted((backup_path for backup_path in BACKUP_FOLDER.glob(f"db.{BACKUP_KIND}.*") if backup_path.is_file()), key=lambda backup_path: backup_path.stat().st_mtime, reverse=True)
    for old_file in files[keep:]:
        try:
            old_file.unlink()
            # 1.24.46: the screenshots saved with that backup go with it
            old_screenshots = screenshot_archive_for(old_file)
            if old_screenshots is not None:
                old_screenshots.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove the old backup %s", old_file.name)


def _take_lock():
    BACKUP_FOLDER.mkdir(exist_ok=True)
    lock_path = BACKUP_FOLDER / LOCK_FILE_NAME
    try:
        if lock_path.exists() and time.time() - lock_path.stat().st_mtime > LOCK_STALE_SECONDS:
            lock_path.unlink()
        os.close(os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        return lock_path
    except OSError:
        return None


def run_backup_if_due(force=False):
    """Returns the path of the backup it made, or None when none was due or another process is making one."""
    if not force and not backup_is_due():
        return None
    lock_path = _take_lock()
    if lock_path is None:
        return None
    try:
        if not force and not backup_is_due():
            return None
        path = make_database_backup(BACKUP_KIND)
        record_backup_file(path)
        prune_automatic_backups()
        sync_backup_records()
        return path
    except BackupError:
        logger.exception("The automatic backup failed")
        return None
    finally:
        try:
            lock_path.unlink()
        except OSError:
            pass


def run_alert_delivery():
    from .alert_feed import deliver_alerts

    return deliver_alerts()


def run_endpoint_checks_job():
    """1.24.54: open the addresses that are due. A missing table (database update not run yet) is not an error here."""
    from django.db import OperationalError, ProgrammingError

    from .endpoint_checks import run_endpoint_checks

    try:
        return run_endpoint_checks()
    except (OperationalError, ProgrammingError):
        return 0


def api_check_seconds():
    """1.24.69: how often the APIs are checked while nobody is looking. API_CHECK_SECONDS=0 switches it off."""
    seconds = int(setting_value("API_CHECK_SECONDS"))
    return max(10, seconds) if seconds > 0 else 0


def run_api_checks_forever(stop_event=None):
    from django.db import OperationalError, ProgrammingError

    from .api_checks import run_api_checks_if_due

    while not (stop_event and stop_event.is_set()):
        time.sleep(api_check_seconds() or 30)  # while off, look again in 30 seconds
        close_old_connections()
        try:
            if api_check_seconds():
                run_api_checks_if_due(api_check_seconds())
        except (OperationalError, ProgrammingError):
            pass  # the database update has not run yet
        except Exception:
            logger.exception("The API check failed")


def run_jobs_forever(stop_event=None):
    last_alert_run = 0.0
    while not (stop_event and stop_event.is_set()):
        close_old_connections()
        try:
            run_backup_if_due()
            alert_every = max(1, int(setting_value("ALERT_CHECK_MINUTES"))) * 60  # read each time, so a change applies
            if time.time() - last_alert_run >= alert_every:
                last_alert_run = time.time()
                run_endpoint_checks_job()  # before the alerts, so an address that just stopped answering is in them
                run_alert_delivery()
        except Exception:  # keep the loop alive; the next minute tries again
            logger.exception("A scheduled job failed")
        time.sleep(60)


def start_background_jobs():
    """Start the jobs on a background thread, once per process. Does nothing when OPS_SCHEDULER=0."""
    global _started
    if os.environ.get("OPS_SCHEDULER", "1") == "0":
        return False
    with _start_guard:
        if _started:
            return False
        _started = True
    threading.Thread(target=run_jobs_forever, name="ops-reports-jobs", daemon=True).start()
    threading.Thread(target=run_api_checks_forever, name="ops-reports-api-checks", daemon=True).start()
    return True
