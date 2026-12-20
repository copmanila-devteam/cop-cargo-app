"""Release 1.24.2: the audit log names the person who acted, and Excel exports list remarks by owner."""
import io
import re
from pathlib import Path
from types import SimpleNamespace

import openpyxl
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from cashier.remarks_views import REMARK_EXPORT_HEADERS, remark_export_cells
from ops_reports.maintenance import forget_cached_state
from ops_reports.models import AuditLog

PROJECT_ROOT = Path(settings.BASE_DIR)
AUTHENTICATION_MIDDLEWARE = "django.contrib.auth.middleware.AuthenticationMiddleware"
CURRENT_REQUEST_MIDDLEWARE = "ops_reports.request_context.CurrentRequestMiddleware"
FIXED_EXPORT_HEADERS = ["Leader Name", "Origin", "Campus", "Service Schedule", "Date & Time Arrived", "Vehicle Type",
                        "Number of Members", "Subsidy Amount", "Amount Released"]


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


class AuditLogActorTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(forget_cached_state)

    def test_request_is_remembered_after_the_person_is_known(self):
        middleware = settings.MIDDLEWARE
        self.assertIn(CURRENT_REQUEST_MIDDLEWARE, middleware)
        self.assertGreater(middleware.index(CURRENT_REQUEST_MIDDLEWARE), middleware.index(AUTHENTICATION_MIDDLEWARE))

    def test_a_change_made_through_the_portal_names_the_person_who_made_it(self):
        system_admin = make_user("root@example.org", "ADMIN", is_superuser=True)
        self.client.force_login(system_admin)
        response = self.client.post("/reports/api/maintenance/", {"is_enabled": False, "message": "Checked", "expected_back": ""},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 200)
        entries = AuditLog.objects.filter(action="update_maintenance")
        self.assertTrue(entries.exists())
        for entry in entries:
            self.assertEqual(entry.actor, system_admin)
            self.assertEqual(entry.actor_email, "root@example.org")


class RemarkExportColumnTests(SimpleTestCase):
    def test_each_owner_has_a_column(self):
        self.assertEqual(REMARK_EXPORT_HEADERS, ["System Remarks", "Pastor Remarks", "Cashier Remarks", "Accounting Remarks"])

    def test_cells_follow_the_header_order_and_name_the_author(self):
        trip = SimpleNamespace(pk=7, remarks="(LATE - 12 mins)")
        remarks_by_trip = {7: {"PTR": {"description": "Approved late arrival", "user_name": "Daniel Cruz"},
                               "ACNT": {"description": "Checked", "user_name": "Noel Aquino"}}}
        self.assertEqual(remark_export_cells(trip, remarks_by_trip),
                         ["(LATE - 12 mins)", "Approved late arrival (Daniel Cruz)", "", "Checked (Noel Aquino)"])

    def test_a_trip_without_any_remark_has_four_empty_cells(self):
        self.assertEqual(remark_export_cells(SimpleNamespace(pk=1, remarks=None), {}), ["", "", "", ""])


class PastorExportFileTests(TestCase):
    def test_downloaded_file_has_the_remark_owner_columns(self):
        self.client.force_login(make_user("pastor@example.org", "PTR"))
        response = self.client.post("/approval-history/", {"week": "Week 12"})
        self.assertEqual(response.status_code, 200)
        worksheet = openpyxl.load_workbook(io.BytesIO(response.content)).active
        header_row = [cell.value for cell in worksheet[1]]
        self.assertEqual(header_row, FIXED_EXPORT_HEADERS + REMARK_EXPORT_HEADERS)


class ReportsAppExportTests(SimpleTestCase):
    def setUp(self):
        self.export_source = (PROJECT_ROOT / "ops_reports" / "frontend" / "src" / "lib" / "xlsxio.ts").read_text(encoding="utf-8")

    def test_uploaded_export_is_accepted_with_the_old_and_the_new_remarks_header(self):
        self.assertIn("SYSTEM_REMARKS_COLUMN = 'System Remarks'", self.export_source)
        self.assertIn("header[index] === SYSTEM_REMARKS_COLUMN", self.export_source)

    def test_records_export_lists_remarks_by_owner(self):
        for column in ("'System remarks'", "'Pastor remarks'", "'Cashier remarks'", "'Accounting remarks'"):
            self.assertIn(column, self.export_source)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_3.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
