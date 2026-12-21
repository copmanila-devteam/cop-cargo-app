"""Tests for the Server logs page: it reads the end of the Apache logs for the System Admin and saves nothing."""
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings

from cashier.models import Campus

from .models import AuditLog
from .server_logs import DEFAULT_LINE_COUNT, MAX_READ_BYTES, read_last_lines, requested_line_count

SERVER_LOGS_URL = "/reports/api/server-logs/"


def make_user(email, type_, **extra):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="secret-pass", type=type_, campus=campus, **extra)


class ReadLastLinesTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.log_path = Path(folder.name) / "error_log"

    def test_returns_only_the_newest_lines(self):
        self.log_path.write_text("".join(f"line {number}\n" for number in range(1, 11)), encoding="utf-8")
        self.assertEqual(read_last_lines(self.log_path, 3), ["line 8", "line 9", "line 10"])

    def test_big_log_gives_whole_lines_from_its_end(self):
        line_total = MAX_READ_BYTES // 8 * 3  # several times more text than is read
        self.log_path.write_text("".join(f"line {number}\n" for number in range(1, line_total + 1)), encoding="utf-8")
        self.assertEqual(read_last_lines(self.log_path, 2), [f"line {line_total - 1}", f"line {line_total}"])

    def test_empty_log_gives_no_lines(self):
        self.log_path.write_text("", encoding="utf-8")
        self.assertEqual(read_last_lines(self.log_path, 200), [])


class LineCountTests(SimpleTestCase):
    def test_only_the_offered_counts_are_used(self):
        self.assertEqual(requested_line_count("500"), 500)
        self.assertEqual(requested_line_count("999999"), DEFAULT_LINE_COUNT)
        self.assertEqual(requested_line_count("abc"), DEFAULT_LINE_COUNT)
        self.assertEqual(requested_line_count(None), DEFAULT_LINE_COUNT)


class ServerLogsApiTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.error_path = Path(folder.name) / "error_log"
        self.access_path = Path(folder.name) / "access_log"
        self.error_path.write_text("first\nsecond\nthird\n", encoding="utf-8")
        self.access_path.write_text("GET / 200\n", encoding="utf-8")
        log_settings = override_settings(APACHE_LOG_FILES={"error": str(self.error_path), "access": str(self.access_path)})
        log_settings.enable()
        self.addCleanup(log_settings.disable)
        self.admin = make_user("admin@example.org", "ADMIN", is_superuser=True, is_staff=True)

    def test_system_admin_reads_the_error_log_by_default(self):
        self.client.force_login(self.admin)
        answer = self.client.get(SERVER_LOGS_URL).json()
        self.assertEqual(answer["lines"], ["first", "second", "third"])
        self.assertEqual(answer["file"], "error_log")
        self.assertEqual(answer["error"], "")

    def test_access_log_can_be_chosen(self):
        self.client.force_login(self.admin)
        answer = self.client.get(SERVER_LOGS_URL, {"log": "access"}).json()
        self.assertEqual(answer["lines"], ["GET / 200"])

    def test_unknown_log_is_refused(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(SERVER_LOGS_URL, {"log": "../secret"}).status_code, 400)

    def test_other_roles_are_refused(self):
        self.client.force_login(make_user("front@example.org", "FI"))
        self.assertEqual(self.client.get(SERVER_LOGS_URL).status_code, 403)

    def test_missing_file_gives_a_message_not_an_error_page(self):
        self.client.force_login(self.admin)
        with override_settings(APACHE_LOG_FILES={"error": str(self.error_path.with_name("missing_log"))}):
            answer = self.client.get(SERVER_LOGS_URL).json()
        self.assertEqual(answer["lines"], [])
        self.assertIn("Cannot read this log", answer["error"])

    def test_reading_the_log_saves_nothing_to_the_database(self):
        self.client.force_login(self.admin)
        audit_rows_before = AuditLog.objects.count()
        self.client.get(SERVER_LOGS_URL)
        self.assertEqual(AuditLog.objects.count(), audit_rows_before)
