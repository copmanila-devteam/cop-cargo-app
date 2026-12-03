# Database migration recovery

Use the project migration files as the source of truth. Take a database backup
before applying changes, and stop the application while repairing its database.

## Legacy Account migration-history mismatch

`scripts/repair_legacy_account_migrations.py` handles one specific SQLite
condition: Account tables and fields already exist, but
`Account.0001_initial` / `Account.0002_initial` are missing from
`django_migrations`. This can happen when Django reports that an already-applied
admin migration precedes the newly added custom-user migration.

The script checks the expected Account tables, columns, and prerequisite
migration records. It is a dry run unless `--apply` is passed. With `--apply`,
it makes a SQLite backup beside the database before inserting the missing
records. Do not use it to create a fresh database or when any expected table or
column is missing; use normal Django migrations in those cases.

From the repository root in PowerShell:

```powershell
.\venv\Scripts\python.exe scripts\repair_legacy_account_migrations.py
.\venv\Scripts\python.exe scripts\repair_legacy_account_migrations.py --apply
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py check
```

For a different SQLite file, pass `--database C:\path\to\db.sqlite3`. Review the
dry-run output and backup path before proceeding.

## Missing invite tables

`cashier/migrations/0005_ensure_invite_tables.py` creates the `leader_invite`
and `invite_claim` tables only when they are absent. It is safe to run on
databases where the initial migration already created them:

```powershell
.\venv\Scripts\python.exe manage.py migrate
```

Do not delete rows from `django_migrations` or use `--fake` as a general fix.
Only reconcile migration records after confirming that the corresponding
schema is already present and matches the migration state.
