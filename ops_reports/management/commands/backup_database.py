"""
python manage.py backup_database           take an automatic ("hourly") backup now if the newest is older than BACKUP_INTERVAL_MINUTES
python manage.py backup_database --force   take one now whatever the age
"""
from django.core.management.base import BaseCommand

from ops_reports.scheduler import run_backup_if_due


class Command(BaseCommand):
    help = "Take an automatic database backup (the site also does this by itself every hour)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Back up even if the newest backup is recent.")

    def handle(self, *args, **options):
        path = run_backup_if_due(force=options["force"])
        self.stdout.write(f"Backup written: {path.name}" if path else "No backup needed right now.")
