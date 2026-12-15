from django.apps import AppConfig


class OpsReportsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "ops_reports"
    verbose_name = "CarGo Operations Reports"

    def ready(self):
        """Changing cashier data throws away the cached reports so the next page load shows it at once."""
        from django.db.models.signals import post_delete, post_save

        from cashier.models import CargoDetails, Cashier, CashierImage, RemarksList, Voucher

        from .data_cache import bump_data_version

        for model in (Cashier, CargoDetails, CashierImage, RemarksList, Voucher):
            post_save.connect(bump_data_version, sender=model, dispatch_uid=f"ops-reports-save-{model.__name__}")
            post_delete.connect(bump_data_version, sender=model, dispatch_uid=f"ops-reports-delete-{model.__name__}")

        from .audit import connect_audit_signals

        connect_audit_signals()

        self.start_background_jobs_for_the_dev_server()

    @staticmethod
    def start_background_jobs_for_the_dev_server():
        """`manage.py runserver` runs the site in a child process (RUN_MAIN=true); start the hourly backup and alert jobs there.
        Under gunicorn the same jobs are started from cargo_reports/wsgi.py."""
        import os
        import sys

        if "runserver" in sys.argv and (os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv):
            from .scheduler import start_background_jobs

            start_background_jobs()
