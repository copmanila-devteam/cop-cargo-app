"""
python manage.py run_scheduled_jobs [--once]

Runs the hourly backup and the alert emails in this process. Use it when the website process has OPS_SCHEDULER=0.
"""
from django.core.management.base import BaseCommand

from ops_reports.scheduler import run_alert_delivery, run_backup_if_due, run_jobs_forever


class Command(BaseCommand):
    help = "Run the hourly database backup and the alert delivery."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Run each job once and exit.")

    def handle(self, *args, **options):
        if options["once"]:
            backup = run_backup_if_due()
            delivered = run_alert_delivery()
            self.stdout.write(f"Backup: {backup.name if backup else 'not due'}. Alerts sent: {delivered}.")
            return
        self.stdout.write("Scheduled jobs running. Press Ctrl+C to stop.")
        run_jobs_forever()
