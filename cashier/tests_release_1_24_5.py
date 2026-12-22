"""Release 1.24.5: view-only Fare matrix, the leader who booked on Trip Approvals, and export weeks that show their dates."""
import re
from datetime import date, datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Campus, Cashier
from cashier.release_notes_data import RELEASES
from cashier.views import ReportsView
from ops_reports.permissions import PERMISSION_BY_CODE, has_permission

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_SOURCE = PROJECT_ROOT / "ops_reports" / "frontend" / "src"
FARES_URL = "/reports/api/fares/"
RECORDS_URL = "/reports/api/records/"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


class ViewOnlyFareMatrixTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_accounting_reads_the_fare_matrix_without_edit_rights(self):
        accountant = make_user("accountant@example.org", "ACNT")
        self.assertTrue(has_permission(accountant, "view_fares"))
        self.assertFalse(has_permission(accountant, "edit_fares"))
        self.client.force_login(accountant)
        response = self.client.get(FARES_URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["can_edit"], False)

    def test_people_who_edit_fares_are_told_so(self):
        self.client.force_login(make_user("admin@example.org", "ADMIN"))
        self.assertEqual(self.client.get(FARES_URL).json()["can_edit"], True)

    def test_pastor_still_cannot_open_it(self):
        # Release 1.24.7 opened the view to the Cashier; the Pastor still has no access
        self.client.force_login(make_user("pastor@example.org", "PTR"))
        self.assertEqual(self.client.get(FARES_URL).status_code, 403)

    def test_view_permission_can_be_given_or_taken_in_the_matrix(self):
        self.assertFalse(PERMISSION_BY_CODE["view_fares"].is_system)
        self.assertIn("ACNT", PERMISSION_BY_CODE["view_fares"].default_roles)


class TripApprovalsLeaderTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_waiting_trip_carries_the_leader_who_booked_it(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        leader = make_user("leader@example.org", "LE", first_name="Maria", last_name="Santos", is_active_leader=True)
        today = timezone.localdate()
        Cashier.objects.create(leader=leader, campus=campus, date=today,
                               time_arrived=timezone.make_aware(datetime(today.year, today.month, today.day, 9, 40)))
        self.client.force_login(make_user("ops@example.org", "MGMT"))
        approvals = self.client.get(RECORDS_URL).json()["approvals"]
        self.assertEqual(len(approvals), 1)
        self.assertEqual(approvals[0]["leader"], "Maria Santos")
        self.assertEqual(approvals[0]["status"], "pending")

    def test_reports_page_shows_the_leader_column(self):
        approvals_page = (FRONTEND_SOURCE / "pages" / "Approvals.tsx").read_text(encoding="utf-8")
        self.assertIn("Leader who booked", approvals_page)
        self.assertIn("Pastor approved", approvals_page)


class ExportWeekTests(SimpleTestCase):
    # The week rule changed to Monday-to-Sunday calendar weeks in release 1.24.7; see tests_release_1_24_7.py.

    def test_export_form_follows_the_selected_period(self):
        # 1.24.79 replaced the Week list with the period selected on the page.
        export_button = (FRONTEND_SOURCE / "components" / "ExportButton.tsx").read_text(encoding="utf-8")
        self.assertIn("exportRangeOf(dataset.year, ui.period, ui.d0, ui.d1)", export_button)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_6.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
