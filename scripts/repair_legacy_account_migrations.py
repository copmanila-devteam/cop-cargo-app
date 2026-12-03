"""Reconcile Account migration records when their schema already exists.

This SQLite-only recovery utility is intentionally dry-run by default.
"""

import argparse
import sqlite3
from datetime import datetime
from pathlib import Path


EXPECTED_COLUMNS = {
    "Account_authroute": {"id", "name", "code", "url", "updated_on"},
    "Account_usertype": {
        "id",
        "password",
        "last_login",
        "is_superuser",
        "is_staff",
        "is_active",
        "date_joined",
        "type",
        "is_active_leader",
        "email",
        "first_name",
        "campus_id",
        "last_name",
        "date_approved",
        "go_group_id",
    },
    "Account_usertype_groups": {"usertype_id", "group_id"},
    "Account_usertype_user_permissions": {"usertype_id", "permission_id"},
    "campus": {"id", "name"},
}

ACCOUNT_MIGRATIONS = ("0001_initial", "0002_initial")
REQUIRED_HISTORY = {
    ("admin", "0001_initial"),
    ("auth", "0012_alter_user_first_name_max_length"),
    ("cashier", "0001_initial"),
}


def table_names(connection):
    return {
        row[0]
        for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table'"
        )
    }


def verify_schema(connection):
    tables = table_names(connection)
    if "django_migrations" not in tables:
        raise RuntimeError("django_migrations is missing; use Django migrations normally.")

    for table, expected_columns in EXPECTED_COLUMNS.items():
        if table not in tables:
            raise RuntimeError(
                f"Required table {table!r} is missing; refusing to stamp migrations."
            )
        actual_columns = {
            row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')
        }
        missing_columns = expected_columns - actual_columns
        if missing_columns:
            names = ", ".join(sorted(missing_columns))
            raise RuntimeError(
                f"Table {table!r} is missing expected columns: {names}; "
                "refusing to stamp migrations."
            )

    applied = {
        (row[0], row[1])
        for row in connection.execute("SELECT app, name FROM django_migrations")
    }
    missing_dependencies = REQUIRED_HISTORY - applied
    if missing_dependencies:
        formatted = ", ".join(
            f"{app}.{name}" for app, name in sorted(missing_dependencies)
        )
        raise RuntimeError(
            "This database does not match the legacy migration-history scenario. "
            f"Missing prerequisite records: {formatted}"
        )

    return applied


def create_backup(database):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = database.with_name(
        f"{database.stem}.before-account-migration-repair-{stamp}{database.suffix}"
    )
    suffix = 1
    while backup.exists():
        backup = database.with_name(
            f"{database.stem}.before-account-migration-repair-{stamp}-{suffix}"
            f"{database.suffix}"
        )
        suffix += 1

    source = sqlite3.connect(database)
    destination = sqlite3.connect(backup)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    return backup


def repair(database, apply):
    if not database.is_file():
        raise RuntimeError(f"Database file does not exist: {database}")

    connection = sqlite3.connect(database)
    try:
        applied = verify_schema(connection)
        missing = [
            ("Account", name)
            for name in ACCOUNT_MIGRATIONS
            if ("Account", name) not in applied
        ]

        if not missing:
            print("Both Account migration records are already present; no changes needed.")
            return

        print("Schema checks passed. Migration records that would be added:")
        for app, name in missing:
            print(f"  {app}.{name}")

        if not apply:
            print("Dry run only. Re-run with --apply to back up the database and record them.")
            return

        backup = create_backup(database)
        try:
            connection.execute("BEGIN IMMEDIATE")
            for app, name in missing:
                connection.execute(
                    """
                    INSERT INTO django_migrations (app, name, applied)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    """,
                    (app, name),
                )
            connection.commit()
        except sqlite3.Error:
            connection.rollback()
            raise

        print(f"Migration records added. Database backup: {backup}")
    finally:
        connection.close()


def main():
    project_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=project_root / "db.sqlite3",
        help="SQLite database to inspect (default: project db.sqlite3)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Back up the database and add the verified migration records",
    )
    args = parser.parse_args()

    try:
        repair(args.database.resolve(), args.apply)
    except (OSError, sqlite3.Error, RuntimeError) as error:
        parser.exit(2, f"ERROR: {error}\n")


if __name__ == "__main__":
    main()
