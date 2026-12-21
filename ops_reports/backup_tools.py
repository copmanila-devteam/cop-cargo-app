"""
Database backups: make one, list the ones on disk, restore one.

Backups are files in <project>/backups named  db.<kind>.<YYYYmmdd-HHMMSS>.<sqlite3|sql>
(kind is "manual", "before-migrate", "before-restore", ...). Each file gets a row in the Backup table so the
Backups page can list it. Files that disappear from disk are marked "missing", never silently dropped.

1.24.46: each database backup gets a companion  screenshots.<kind>.<stamp>.zip  with the pictures of Report an issue
(settings.ISSUE_SCREENSHOT_ROOT). Restoring a backup puts its pictures back too. No companion is written when there are no pictures.
"""
import datetime
import os
import re
import shutil
import sqlite3
import logging
import subprocess
import zipfile
from pathlib import Path

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone

BACKUP_FOLDER = Path(settings.BASE_DIR) / "backups"
BACKUP_FILE_PATTERN = re.compile(r"^db\.(?P<kind>[a-z0-9-]+)\.(?P<stamp>\d{8}-\d{6})\.(?P<extension>sqlite3|sql)$")
STATUS_OK = "ok"
STATUS_MISSING = "missing"
logger = logging.getLogger(__name__)


class BackupError(Exception):
    """A backup or restore that cannot go ahead; the message is safe to show the System Admin."""


def backup_kind_of(file_name):
    match = BACKUP_FILE_PATTERN.match(file_name)
    return match.group("kind") if match else "other"


def screenshot_folder():
    return Path(str(settings.ISSUE_SCREENSHOT_ROOT))


def screenshot_archive_for(database_backup_path):
    """db.manual.20261221-101500.sqlite3 -> screenshots.manual.20261221-101500.zip in the same folder."""
    match = BACKUP_FILE_PATTERN.match(Path(database_backup_path).name)
    if not match:
        return None
    return Path(database_backup_path).with_name(f"screenshots.{match.group('kind')}.{match.group('stamp')}.zip")


def archive_issue_screenshots(database_backup_path):
    """
    Zip the screenshot folder beside a database backup. Returns the zip's path, or None when there is nothing to keep.
    A problem here is logged and never fails the database backup, which matters more.
    """
    archive_path = screenshot_archive_for(database_backup_path)
    folder = screenshot_folder()
    try:
        pictures = sorted(path for path in folder.iterdir() if path.is_file()) if folder.is_dir() else []
        if archive_path is None or not pictures:
            return None
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_STORED) as archive:  # JPEG and PNG are already compressed
            for picture in pictures:
                archive.write(picture, picture.name)
        return archive_path
    except OSError:
        logger.exception("Could not back up the issue screenshots beside %s", Path(database_backup_path).name)
        return None


def restore_issue_screenshots(database_backup_path):
    """
    Put back the pictures saved with a database backup. Returns how many were written.
    Pictures added after that backup are left alone; only plain file names are written, never a path.
    """
    archive_path = screenshot_archive_for(database_backup_path)
    if archive_path is None or not archive_path.is_file():
        return 0
    folder = screenshot_folder()
    restored_count = 0
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(archive_path) as archive:
            for member in archive.infolist():
                if member.is_dir() or Path(member.filename).name != member.filename:
                    continue
                (folder / member.filename).write_bytes(archive.read(member))
                restored_count += 1
    except (OSError, zipfile.BadZipFile):
        logger.exception("Could not restore the issue screenshots from %s", archive_path.name)
    return restored_count


def make_database_backup(kind="manual", database_alias="default"):
    """Write a consistent copy of the database into the backups folder and return its path."""
    connection = connections[database_alias]
    engine = connection.settings_dict["ENGINE"]
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    BACKUP_FOLDER.mkdir(exist_ok=True)

    if engine.endswith("sqlite3"):
        destination = BACKUP_FOLDER / f"db.{kind}.{stamp}.sqlite3"
        source = sqlite3.connect(str(connection.settings_dict["NAME"]))
        target = sqlite3.connect(str(destination))
        try:
            with target:
                source.backup(target)  # safe while the database is in use
        finally:
            target.close()
            source.close()
        archive_issue_screenshots(destination)
        return destination

    if "postgresql" in engine and shutil.which("pg_dump"):
        database_settings = connection.settings_dict
        destination = BACKUP_FOLDER / f"db.{kind}.{stamp}.sql"
        command = ["pg_dump", "-h", database_settings.get("HOST") or "localhost", "-p", str(database_settings.get("PORT") or 5432), "-U", database_settings.get("USER") or "", "-f", str(destination), database_settings["NAME"]]
        environment = {**os.environ, "PGPASSWORD": database_settings.get("PASSWORD") or ""}
        if subprocess.run(command, env=environment).returncode == 0:
            archive_issue_screenshots(destination)
            return destination
    raise BackupError("Could not make a backup. Back up the database yourself.")


def record_backup_file(path):
    """Create or refresh the Backup row for one file on disk."""
    from .models import Backup

    stat = path.stat()
    taken_at = datetime.datetime.fromtimestamp(stat.st_mtime, tz=datetime.timezone.utc)
    backup, _created = Backup.objects.update_or_create(file=path.name, defaults={"size": stat.st_size, "taken_at": taken_at, "status": STATUS_OK})
    return backup


def sync_backup_records():
    """Make the Backup table match the backups folder. Safe to run any number of times."""
    from .models import Backup

    on_disk = {path.name: path for path in BACKUP_FOLDER.glob("db.*") if path.is_file() and BACKUP_FILE_PATTERN.match(path.name)} if BACKUP_FOLDER.exists() else {}
    with transaction.atomic():
        for path in on_disk.values():
            record_backup_file(path)
        Backup.objects.exclude(file__in=list(on_disk)).exclude(status=STATUS_MISSING).update(status=STATUS_MISSING)


def backup_path_for(backup):
    """The file of a Backup row, only if it really sits inside the backups folder."""
    path = (BACKUP_FOLDER / backup.file).resolve()
    if path.parent != BACKUP_FOLDER.resolve() or not path.is_file():
        raise BackupError("That backup file is no longer on the server.")
    return path


def restore_sqlite_backup(backup_path, database_alias="default"):
    """
    Replace the live SQLite database with a backup. A safety backup ("before-restore") is made first.
    Returns the path of that safety backup.
    """
    connection = connections[database_alias]
    if not connection.settings_dict["ENGINE"].endswith("sqlite3") or backup_path.suffix != ".sqlite3":
        raise BackupError("Restore from this page only works for SQLite backups. Restore a .sql dump with psql instead.")

    check = sqlite3.connect(f"file:{backup_path}?mode=ro", uri=True)
    try:
        if check.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise BackupError("That backup file failed its integrity check, so it was not restored.")
    finally:
        check.close()

    safety_backup = make_database_backup("before-restore", database_alias)
    source = sqlite3.connect(str(backup_path))
    target = sqlite3.connect(str(connection.settings_dict["NAME"]))
    try:
        with target:
            source.backup(target)
    finally:
        target.close()
        source.close()
    connection.close()
    restore_issue_screenshots(backup_path)
    return safety_backup
