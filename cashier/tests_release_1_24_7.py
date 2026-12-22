"""Release 1.24.7: Approval history and its export use Monday-to-Sunday calendar weeks; Cashiers can read the Fare matrix."""
import re
from datetime import date
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from cashier import calendar_weeks
from cashier.forms import ReportFilterForm
from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from cashier.views import ReportsView
from ops_reports.permissions import has_permission

PROJECT_ROOT = Path(settings.BASE_DIR)
SUNDAY_IN_WEEK_51 = date(2026, 12, 20)
SATURDAY_AFTER_NEW_YEAR = date(2027, 1, 2)


def make_user(email, user_type):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus)


class CalendarWeekTests(SimpleTestCase):
    def test_a_week_runs_monday_to_sunday(self):
        self.assertEqual(calendar_weeks.calendar_week_range(51, SUNDAY_IN_WEEK_51), (date(2026, 12, 14), date(2026, 12, 20)))
        self.assertEqual(calendar_weeks.calendar_week_range(1, SUNDAY_IN_WEEK_51), (date(2025, 12, 29), date(2026, 1, 4)))

    def test_week_numbers_match_the_calendar_week_of_the_day(self):
        self.assertEqual(calendar_weeks.current_week_name(SUNDAY_IN_WEEK_51), "Week 51")
        self.assertEqual(calendar_weeks.current_week_name(date(2026, 12, 21)), "Week 52")

    def test_a_year_with_53_weeks_lists_week_53(self):
        choices = calendar_weeks.calendar_week_choices(SUNDAY_IN_WEEK_51)
        self.assertEqual(len(choices), 53)
        self.assertEqual(choices[50], ("Week 51", "Week 51 · Dec 14 to Dec 20"))
        self.assertEqual(len(calendar_weeks.calendar_week_choices(date(2025, 6, 1))), 52)

    def test_early_january_still_belongs_to_the_last_week_of_the_year_before(self):
        self.assertEqual(calendar_weeks.calendar_year_and_week(SATURDAY_AFTER_NEW_YEAR), (2026, 53))
        self.assertEqual(calendar_weeks.calendar_week_range(53, SATURDAY_AFTER_NEW_YEAR), (date(2026, 12, 28), date(2027, 1, 3)))

    def test_reports_app_uses_the_same_rule(self):
        """exportWeeks.test.ts expects Week 51 of 2026 to run 14 to 20 December and 2026 to have 53 weeks."""
        export_weeks_source = (PROJECT_ROOT / "ops_reports" / "frontend" / "src" / "lib" / "exportWeeks.ts").read_text(encoding="utf-8")
        self.assertIn("firstWeekMondayOf", export_weeks_source)
        self.assertNotIn("WEDNESDAY", export_weeks_source)


class ApprovalHistoryWeekTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_view_and_form_follow_the_calendar_week(self):
        with mock.patch("cashier.calendar_weeks.today_in_portal_time", return_value=SUNDAY_IN_WEEK_51):
            self.assertEqual(ReportsView()._get_date_range_from_week("Week 51"), (date(2026, 12, 14), date(2026, 12, 20)))
            form = ReportFilterForm()
            self.assertEqual(form.fields["week"].initial, "Week 51")
            self.assertEqual(len(form.fields["week"].choices), 53)
            self.assertTrue(ReportFilterForm({"week": "Week 53"}).is_valid())

    def test_pastor_page_and_export_still_work(self):
        self.client.force_login(make_user("pastor@example.org", "PTR"))
        self.assertEqual(self.client.get("/approval-history/").status_code, 200)
        week = calendar_weeks.current_week_name()
        data = self.client.get(f"/approval-history/{week}", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(data.status_code, 200)
        export = self.client.post("/approval-history/", {"week": week})
        self.assertEqual(export.status_code, 200)
        self.assertIn(f"CW{week.split()[1]}.xlsx", export["Content-Disposition"])


class CashierFareMatrixTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_cashier_reads_the_fare_matrix_but_cannot_edit(self):
        cashier = make_user("cashier@example.org", "FI")
        self.assertTrue(has_permission(cashier, "view_fares"))
        self.assertFalse(has_permission(cashier, "edit_fares"))
        self.client.force_login(cashier)
        response = self.client.get("/reports/api/fares/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["can_edit"], False)
        self.assertIn("view_fares", self.client.get("/reports/api/records/").json()["viewer"]["permissions"])


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_8.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
