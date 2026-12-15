"""
Database backups: make one, list the ones on disk, restore one.

Backups are files in <project>/backups named  db.<kind>.<YYYYmmdd-HHMMSS>.<sqlite3|sql>
(kind is "manual", "before-migrate", "before-restore", ...). Each file gets a row in the Backup table so the
Backups page can list it. Files that disappear from disk are marked "missing", never silently dropped.
"""
import datetime
import os
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

from django.conf import settings
from django.db import connections, transaction
from django.utils import timezone

BACKUP_FOLDER = Path(settings.BASE_DIR) / "backups"
BACKUP_FILE_PATTERN = re.compile(r"^db\.(?P<kind>[a-z0-9-]+)\.(?P<stamp>\d{8}-\d{6})\.(?P<extension>sqlite3|sql)$")
STATUS_OK = "ok"
STATUS_MISSING = "missing"


class BackupError(Exception):
    """A backup or restore that cannot go ahead; the message is safe to show the System Admin."""


def backup_kind_of(file_name):
    match = BACKUP_FILE_PATTERN.match(file_name)
    return match.group("kind") if match else "other"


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
        return destination

    if "postgresql" in engine and shutil.which("pg_dump"):
        database_settings = connection.settings_dict
        destination = BACKUP_FOLDER / f"db.{kind}.{stamp}.sql"
        command = ["pg_dump", "-h", database_settings.get("HOST") or "localhost", "-p", str(database_settings.get("PORT") or 5432), "-U", database_settings.get("USER") or "", "-f", str(destination), database_settings["NAME"]]
        environment = {**os.environ, "PGPASSWORD": database_settings.get("PASSWORD") or ""}
        if subprocess.run(command, env=environment).returncode == 0:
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
    return safety_backup
