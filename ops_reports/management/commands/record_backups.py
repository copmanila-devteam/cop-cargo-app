"""
python manage.py record_backups

Lists every database backup file in the backups folder on the Backups page (and marks files that were removed).
Safe to run any number of times. Add it to the end of any backup script.
"""
from django.core.management.base import BaseCommand

from ops_reports.backup_tools import sync_backup_records
from ops_reports.models import Backup


class Command(BaseCommand):
    help = "Record the backup files on disk in the Backup table."

    def handle(self, *args, **options):
        sync_backup_records()
        self.stdout.write(self.style.SUCCESS(f"{Backup.objects.count()} backup(s) listed."))
