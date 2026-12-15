"""
python manage.py safe_migrate [--apply] [--no-backup]

Applies migrations without the blockers that come from a database whose migration history is out of step
with its real tables (for example "Migration admin.0001_initial is applied before its dependency
Account.0001_initial", or "table already exists" on an initial migration).

What it does, in order:
  1. Looks for initial migrations that are not recorded but whose tables and columns already exist
     (the same test Django uses for `migrate --fake-initial`).
  2. Dry run by default: lists what it would record and which migrations would then really run.
  3. With --apply: backs up the database, records those migrations as applied (bookkeeping only, no table is
     created, altered or dropped), checks the history is consistent, then runs `migrate`.

It never records a migration whose tables or columns are missing, so a real schema gap still fails loudly
instead of being hidden. It changes no data.
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder

from ops_reports.backup_tools import BackupError, make_database_backup, sync_backup_records


class Command(BaseCommand):
    help = "Apply migrations safely: reconcile an out-of-step migration history first, with a backup and a dry run."

    def add_arguments(self, parser):
        parser.add_argument("--apply", action="store_true", help="Make the changes. Without it, only report.")
        parser.add_argument("--no-backup", action="store_true", help="Skip the backup (not recommended).")
        parser.add_argument("--database", default="default")

    def handle(self, *args, **opts):
        conn = connections[opts["database"]]
        MigrationRecorder(conn).ensure_schema()
        executor = MigrationExecutor(conn)
        applied = set(executor.loader.applied_migrations)

        plan = []
        for leaf in executor.loader.graph.leaf_nodes():
            for key in executor.loader.graph.forwards_plan(leaf):
                if key not in plan:
                    plan.append(key)

        to_record, to_run = [], []
        for key in plan:
            if key in applied:
                continue
            migration = executor.loader.graph.nodes[key]
            soft, _ = executor.detect_soft_applied(None, migration)
            (to_record if soft else to_run).append(key)

        self.stdout.write(self.style.MIGRATE_HEADING("Already in the database, not recorded (will be recorded only):"))
        self.stdout.write("  " + "\n  ".join(f"{app_label}.{migration_name}" for app_label, migration_name in to_record) if to_record else "  none")
        self.stdout.write(self.style.MIGRATE_HEADING("Will really run:"))
        self.stdout.write("  " + "\n  ".join(f"{app_label}.{migration_name}" for app_label, migration_name in to_run) if to_run else "  none")

        if not opts["apply"]:
            self.stdout.write(self.style.WARNING("\nDry run. Nothing changed. Run again with --apply to proceed."))
            return

        if not opts["no_backup"]:
            self.stdout.write(f"\nBackup written to {self._backup(conn)}")

        if to_record:
            recorder = MigrationRecorder(conn)
            for app, name in to_record:
                recorder.record_applied(app, name)
            self.stdout.write(f"Recorded {len(to_record)} migration(s) as applied.")

        MigrationExecutor(conn).loader.check_consistent_history(conn)  # raises if still out of step
        call_command("migrate", database=opts["database"], interactive=False)
        self._record_backups()

        try:
            call_command("makemigrations", check=True, dry_run=True, verbosity=0)
            self.stdout.write(self.style.SUCCESS("Done. Models and migrations agree."))
        except SystemExit:
            self.stdout.write(self.style.WARNING(
                "Done, but some models still differ from their migrations. Run `python manage.py makemigrations --dry-run` to see which."))

    def _backup(self, conn):
        try:
            return make_database_backup("before-migrate", conn.alias)
        except BackupError as problem:
            raise CommandError(f"{problem} Re-run with --no-backup after backing it up yourself.")

    def _record_backups(self):
        """List the backups on the Backups page. The table exists only after migrate, so this runs last and never fails the command."""
        try:
            sync_backup_records()
        except Exception as problem:
            self.stdout.write(self.style.WARNING(f"Could not list the backups on the Backups page yet: {problem}"))
