"""Tests for the Audit log, sign-in tracking, System health and Backups."""
import sqlite3
from contextlib import closing
import tempfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from django.contrib.auth import authenticate, get_user_model
from django.test import TestCase
from django.test.client import RequestFactory

from . import backup_tools
from .backup_tools import BackupError, make_database_backup, restore_sqlite_backup, sync_backup_records
from .models import AuditLog, Backup, LoginAttempt, MatrixHistory

AUDIT_URL = "/reports/api/audit/"
HEALTH_URL = "/reports/api/health/"
BACKUPS_URL = "/reports/api/backups/"
RESTORE_URL = "/reports/api/backups/restore/"


def make_user(email, type_, **extra):
    from cashier.models import Campus

    Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})  # every account belongs to a campus
    return get_user_model().objects.create_user(email=email, password="secret-pass", type=type_, **extra)


def make_cashier_record(leader):
    from cashier.models import Campus, Cashier

    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return Cashier.objects.create(leader=leader, campus=campus, date=date(2026, 11, 22))


class AuditCaptureTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin@example.org", "ADMIN", is_superuser=True)
        self.pastor = make_user("pastor@example.org", "PTR")
        self.client.force_login(self.admin)
        AuditLog.objects.all().delete()  # signing in is itself audited (sign_in); these tests look at other actions

    def test_creating_a_record_is_not_an_edit(self):
        make_cashier_record(self.pastor)
        # 1.24.24: a new trip is recorded as a booking, never as an edit
        self.assertEqual(set(AuditLog.objects.values_list("action", flat=True)), {"create_booking"})

    def test_reject_amount_and_remarks_are_logged_with_old_and_new_values(self):
        record = make_cashier_record(self.pastor)
        record.amount_released = 150
        record.remarks = "Paid in cash"
        record.save()
        record.rejected = True
        record.save()
        actions = set(AuditLog.objects.exclude(action="create_booking").values_list("action", flat=True))
        self.assertEqual(actions, {"update_amount", "update_remarks", "reject"})
        amount_entry = AuditLog.objects.get(action="update_amount")
        self.assertEqual(amount_entry.model, "Cashier")
        self.assertEqual(amount_entry.object_id, str(record.pk))
        self.assertEqual(float(amount_entry.new_value["amount_released"]), 150.0)

    def test_approval_is_logged(self):
        record = make_cashier_record(self.pastor)
        record.approved_by = self.admin
        record.save()
        self.assertTrue(AuditLog.objects.filter(action="approve", object_id=str(record.pk)).exists())

    def test_saving_without_changes_logs_nothing(self):
        record = make_cashier_record(self.pastor)
        record.save()
        self.assertEqual(AuditLog.objects.exclude(action="create_booking").count(), 0)

    def test_the_acting_person_comes_from_the_web_request(self):
        record = make_cashier_record(self.pastor)
        with mock.patch("ops_reports.audit.current_request", return_value=SimpleNamespace(user=self.admin)):
            record.remarks = "Changed in a request"
            record.save()
        self.assertEqual(AuditLog.objects.get(action="update_remarks").actor_email, "admin@example.org")

    def test_fare_change_is_logged_and_kept_in_fare_history(self):
        from cashier.models import Matrix

        fare = Matrix.objects.create(peso_price=100)
        self.assertTrue(AuditLog.objects.filter(action="create_fare").exists())
        fare.peso_price = 120
        fare.save()
        self.assertTrue(AuditLog.objects.filter(action="update_fare", object_id=str(fare.pk)).exists())
        history = MatrixHistory.objects.get(matrix=fare)
        self.assertEqual((float(history.old_price), float(history.new_price)), (100.0, 120.0))

    def test_role_change_is_logged_but_a_login_timestamp_is_not(self):
        self.pastor.type = "MGMT"
        self.pastor.save()
        self.assertTrue(AuditLog.objects.filter(action="update_role", object_id=str(self.pastor.pk)).exists())
        before = AuditLog.objects.exclude(action="sign_in").count()
        self.client.force_login(self.pastor)  # updates last_login with update_fields; the sign-in itself is logged as sign_in
        self.assertEqual(AuditLog.objects.exclude(action="sign_in").count(), before)

    def test_a_logging_failure_never_breaks_the_save(self):
        record = make_cashier_record(self.pastor)
        with mock.patch("ops_reports.models.AuditLog.objects") as broken:
            broken.create.side_effect = RuntimeError("table missing")
            record.remarks = "still saved"
            record.save()
        record.refresh_from_db()
        self.assertEqual(record.remarks, "still saved")


class SignInTrackingTests(TestCase):
    def test_successful_and_failed_sign_ins_are_recorded(self):
        make_user("leader@example.org", "LE")
        self.client.login(username="leader@example.org", password="secret-pass")
        self.client.login(username="leader@example.org", password="wrong")
        self.assertEqual(LoginAttempt.objects.filter(success=True, email="leader@example.org").count(), 1)
        failed = LoginAttempt.objects.get(success=False)
        self.assertEqual(failed.email, "leader@example.org")

    def test_authenticate_without_a_request_still_records_the_failure(self):
        authenticate(username="nobody@example.org", password="x")
        self.assertTrue(LoginAttempt.objects.filter(success=False, email="nobody@example.org").exists())


class SystemAdminAccessTests(TestCase):
    def test_login_required(self):
        for url in (AUDIT_URL, HEALTH_URL, BACKUPS_URL):
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_only_the_system_admin_can_open_the_pages_or_post(self):
        for type_ in ("MGMT", "ACNT", "PTR", "FI", "LE"):
            self.client.force_login(make_user(f"{type_.lower()}@example.org", type_))
            for url in (AUDIT_URL, HEALTH_URL, BACKUPS_URL):
                self.assertEqual(self.client.get(url).status_code, 403, (type_, url))
            self.assertEqual(self.client.post(BACKUPS_URL).status_code, 403)
            self.assertEqual(self.client.post(RESTORE_URL, {}, content_type="application/json").status_code, 403)


class AuditAndHealthApiTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin@example.org", "ADMIN")
        self.client.force_login(self.admin)
        AuditLog.objects.all().delete()  # signing in is itself audited (sign_in); this test counts the edit only

    def test_audit_returns_rows_with_the_fields_the_page_reads(self):
        record = make_cashier_record(self.admin)
        AuditLog.objects.all().delete()  # 1.24.24: creating the trip is recorded too; this test counts the edit only
        record.remarks = "x"
        record.save()
        body = self.client.get(AUDIT_URL).json()
        self.assertEqual(body["total"], 1)
        self.assertFalse(body["truncated"])
        self.assertEqual(set(body["rows"][0]), {"id", "when", "who", "action", "record", "old_value", "new_value"})
        self.assertEqual(body["rows"][0]["action"], "Changed remarks")

    def test_audit_with_missing_tables_asks_for_the_database_update_instead_of_failing(self):
        from django.db import OperationalError

        with mock.patch("ops_reports.system_views.AuditLog.objects") as broken:
            broken.count.side_effect = OperationalError("no such table")
            body = self.client.get(AUDIT_URL).json()
        self.assertTrue(body["setup_needed"])
        self.assertIn("migrate ops_reports", body["message"])

    def test_health_lists_every_check_with_a_status(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(backup_tools, "BACKUP_FOLDER", Path(folder)), mock.patch("ops_reports.system_views.BACKUP_FOLDER", Path(folder)):
            body = self.client.get(HEALTH_URL).json()
        names = [check["check"] for check in body["checks"] if not check["check"].startswith(("Endpoint: ", "API: "))]  # endpoint rows were added in 1.24.54, API rows in 1.24.66
        self.assertEqual(names, ["Database", "Database updates", "Latest backup", "Sign-ins (24 hours)", "Disk space", "Maintenance mode"])
        for check in body["checks"]:
            self.assertIn(check["status"], {"ok", "warn", "fail"})
            self.assertEqual(set(check), {"check", "status", "last_run", "detail"})
        statuses = {check["check"]: check["status"] for check in body["checks"]}
        self.assertEqual(statuses["Database"], "ok")
        self.assertEqual(statuses["Latest backup"], "fail")  # empty folder: no backup yet

    def test_health_counts_failed_sign_ins(self):
        for _ in range(10):
            LoginAttempt.objects.create(email="x@example.org", success=False)
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(backup_tools, "BACKUP_FOLDER", Path(folder)), mock.patch("ops_reports.system_views.BACKUP_FOLDER", Path(folder)):
            checks = {check["check"]: check for check in self.client.get(HEALTH_URL).json()["checks"]}
        self.assertEqual(checks["Sign-ins (24 hours)"]["status"], "warn")
        self.assertIn("10 failed", checks["Sign-ins (24 hours)"]["detail"])


class BackupsTests(TestCase):
    """Runs against a throw-away SQLite file in a temp folder, never the real database or backups folder."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.database_file = Path(self.folder.name) / "live.sqlite3"
        self.backups_folder = Path(self.folder.name) / "backups"
        with closing(sqlite3.connect(self.database_file)) as database, database:
            database.execute("CREATE TABLE people (name TEXT)")
            database.execute("INSERT INTO people VALUES ('before')")
        fake_connection = SimpleNamespace(settings_dict={"ENGINE": "django.db.backends.sqlite3", "NAME": str(self.database_file)}, close=lambda: None)
        patches = [
            mock.patch.object(backup_tools, "connections", {"default": fake_connection}),
            mock.patch.object(backup_tools, "BACKUP_FOLDER", self.backups_folder),
            mock.patch("ops_reports.system_views.BACKUP_FOLDER", self.backups_folder),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.admin = make_user("admin@example.org", "ADMIN")
        self.client.force_login(self.admin)

    def names_in_live_database(self):
        with closing(sqlite3.connect(self.database_file)) as database, database:
            return [row[0] for row in database.execute("SELECT name FROM people")]

    def test_back_up_now_writes_a_file_lists_it_and_logs_it(self):
        body = self.client.post(BACKUPS_URL).json()
        self.assertEqual(len(body["backups"]), 1)
        listed = body["backups"][0]
        self.assertEqual(listed["type"], "manual")
        self.assertEqual(listed["status"], "ok")
        self.assertTrue(listed["restorable"])
        self.assertTrue((self.backups_folder / listed["file"]).is_file())
        self.assertTrue(AuditLog.objects.filter(action="backup_now").exists())

    def test_listing_picks_up_backup_files_made_outside_the_page_and_marks_removed_ones(self):
        migrate_backup = make_database_backup("before-migrate")
        first = self.client.get(BACKUPS_URL).json()["backups"]
        self.assertEqual([item["type"] for item in first], ["before-migrate"])
        migrate_backup.unlink()
        second = self.client.get(BACKUPS_URL).json()["backups"]
        self.assertEqual(second[0]["status"], "missing")
        self.assertFalse(second[0]["restorable"])

    def test_other_files_in_the_folder_are_ignored(self):
        self.backups_folder.mkdir()
        (self.backups_folder / "notes.txt").write_text("not a backup")
        sync_backup_records()
        self.assertEqual(Backup.objects.count(), 0)

    def test_restore_needs_the_exact_file_name(self):
        backup = Backup.objects.get(file=self.client.post(BACKUPS_URL).json()["backups"][0]["file"])
        wrong = self.client.post(RESTORE_URL, {"id": backup.id, "confirm": "yes"}, content_type="application/json")
        self.assertEqual(wrong.status_code, 400)
        unknown = self.client.post(RESTORE_URL, {"id": 9999, "confirm": "x"}, content_type="application/json")
        self.assertEqual(unknown.status_code, 400)
        self.assertEqual(self.names_in_live_database(), ["before"])

    def test_restore_brings_back_the_backup_after_taking_a_safety_backup(self):
        backup_file = make_database_backup("manual")
        sync_backup_records()
        backup = Backup.objects.get(file=backup_file.name)
        with closing(sqlite3.connect(self.database_file)) as database, database:
            database.execute("INSERT INTO people VALUES ('after')")
        self.assertEqual(self.names_in_live_database(), ["before", "after"])
        # the Backup table lives in the test database, not the throw-away one, so it survives the restore
        response = self.client.post(RESTORE_URL, {"id": backup.id, "confirm": backup.file}, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.names_in_live_database(), ["before"])
        self.assertIn("before-restore", response.json()["message"])
        self.assertTrue(any(path.name.startswith("db.before-restore.") for path in self.backups_folder.iterdir()))
        self.assertTrue(AuditLog.objects.filter(action="restore_backup").exists())

    def test_a_damaged_backup_is_refused_and_the_live_data_is_untouched(self):
        self.backups_folder.mkdir()
        damaged = self.backups_folder / "db.manual.20260101-000000.sqlite3"
        damaged.write_bytes(b"this is not a database" * 100)
        with self.assertRaises(Exception):
            restore_sqlite_backup(damaged)
        self.assertEqual(self.names_in_live_database(), ["before"])

    def test_restore_refuses_a_sql_dump(self):
        self.backups_folder.mkdir()
        dump = self.backups_folder / "db.manual.20260101-000000.sql"
        dump.write_text("-- dump")
        with self.assertRaises(BackupError):
            restore_sqlite_backup(dump)

    def test_a_backup_path_outside_the_backups_folder_is_refused(self):
        outside = Backup.objects.create(file="../live.sqlite3", size=1, taken_at="2026-01-01T00:00:00Z")
        with self.assertRaises(BackupError):
            backup_tools.backup_path_for(outside)


class MaintenanceApiTests(TestCase):
    URL = "/reports/api/maintenance/"

    def post(self, payload):
        return self.client.post(self.URL, payload, content_type="application/json")

    def test_superuser_can_switch_it_on_and_off_and_the_middleware_follows(self):
        from .maintenance import current_maintenance_state, forget_cached_state

        self.client.force_login(make_user("root@example.org", "ADMIN", is_superuser=True))
        body = self.post({"is_enabled": True, "message": "Upgrading", "expected_back": "around 4:30 PM"}).json()
        self.assertTrue(body["is_enabled"] and body["can_change"])
        self.assertEqual(body["updated_by"], "root@example.org")
        forget_cached_state()
        self.assertEqual(current_maintenance_state()["message"], "Upgrading")
        self.assertTrue(AuditLog.objects.filter(action="update_maintenance").exists())
        self.assertFalse(self.post({"is_enabled": False, "message": "", "expected_back": ""}).json()["is_enabled"])
        self.assertTrue(self.client.get(self.URL).json()["can_change"])

    def test_the_superuser_is_not_locked_out_while_it_is_on(self):
        self.client.force_login(make_user("root@example.org", "ADMIN", is_superuser=True))
        self.post({"is_enabled": True, "message": "", "expected_back": ""})
        self.assertEqual(self.client.get("/reports/api/maintenance/").status_code, 200)

    def test_an_admin_who_is_not_a_superuser_can_read_it_but_not_change_it(self):
        self.client.force_login(make_user("admin@example.org", "ADMIN"))
        self.assertFalse(self.client.get(self.URL).json()["can_change"])
        self.assertEqual(self.post({"is_enabled": True}).status_code, 403)

    def test_other_roles_are_refused(self):
        self.client.force_login(make_user("ptr@example.org", "PTR"))
        self.assertEqual(self.client.get(self.URL).status_code, 403)
        self.assertEqual(self.post({"is_enabled": True}).status_code, 403)

    def test_bad_input_is_refused(self):
        self.client.force_login(make_user("root@example.org", "ADMIN", is_superuser=True))
        self.assertEqual(self.post({"is_enabled": "yes"}).status_code, 400)
        self.assertEqual(self.post({"is_enabled": True, "message": "x" * 501}).status_code, 400)
        self.assertEqual(self.post({"is_enabled": True, "expected_back": "x" * 101}).status_code, 400)
