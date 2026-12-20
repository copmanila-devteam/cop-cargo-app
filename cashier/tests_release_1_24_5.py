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

    def test_pastor_and_cashier_still_cannot_open_it(self):
        for email, user_type in (("pastor@example.org", "PTR"), ("cashier@example.org", "FI")):
            with self.subTest(role=user_type):
                self.client.force_login(make_user(email, user_type))
                self.assertEqual(self.client.get(FARES_URL).status_code, 403)

    def test_view_permission_can_be_given_or_taken_in_the_matrix(self):
        self.assertFalse(PERMISSION_BY_CODE["view_fares"].is_system)
        self.assertEqual(PERMISSION_BY_CODE["view_fares"].default_roles, ("ACNT", "MGMT", "ADMIN"))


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
    def test_reports_app_uses_the_same_week_rule_as_the_portal_export(self):
        """exportWeeks.test.ts expects Week 51 of 2026 to run 16 to 22 December; the portal must agree."""
        view = ReportsView()
        from unittest import mock
        with mock.patch("cashier.views.datetime") as fake_datetime:
            fake_datetime.now.return_value = datetime(2026, 12, 20)
            self.assertEqual(view._get_date_range_from_week("Week 51"), (date(2026, 12, 16), date(2026, 12, 22)))
            self.assertEqual(view._get_date_range_from_week("Week 1"), (date(2025, 12, 31), date(2026, 1, 6)))

    def test_export_form_opens_on_the_current_week_and_shows_dates(self):
        records_page = (FRONTEND_SOURCE / "pages" / "Records.tsx").read_text(encoding="utf-8")
        self.assertIn("defaultValue={currentExportWeek(today).name}", records_page)
        self.assertIn("{week.label}", records_page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_6.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
