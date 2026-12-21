"""Release 1.24.26: recommendations cover every campus and All campuses."""
import re
from datetime import date, timedelta
from pathlib import Path
from unittest import skipUnless

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES
from ops_reports.insights import ALL_CAMPUSES_LABEL, build_insights, combined_forecast

try:
    import sklearn  # noqa: F401
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
SOURCE_FOLDER = FRONTEND_FOLDER / "src"
THIS_MONDAY = date(2026, 11, 30)
TRIPS_PER_WEEK = {"Main": 6, "North": 4, "South": 3}
MEMBERS_PER_TRIP = 12


def source_of(relative_path):
    return (SOURCE_FOLDER / relative_path).read_text(encoding="utf-8")


def booking_on(day, campus):
    return {"arrived_at": f"{day.isoformat()}T09:00", "campus": campus, "members": MEMBERS_PER_TRIP, "subsidy_amount": 500,
            "amount_released": 500, "remarks": "", "service_day": "Sunday", "service_time": "9:00 AM"}


def steady_history(campuses):
    """Ten full weeks of Sunday bookings for each campus, the same number every week."""
    bookings = []
    for weeks_ago in range(10, 0, -1):
        sunday = THIS_MONDAY - timedelta(weeks=weeks_ago) + timedelta(days=6)
        for campus in campuses:
            bookings += [booking_on(sunday, campus) for _ in range(TRIPS_PER_WEEK[campus])]
    return bookings


def forecast_cards(insights):
    return [insight for insight in insights if insight["kind"] == "forecast"]


class CombinedForecastTests(SimpleTestCase):
    def test_one_campus_alone_gets_no_combined_forecast(self):
        self.assertIsNone(combined_forecast([{"campus": "Main", "next_attendees": 10, "low": 8, "high": 12, "last": 9, "next_groups": 1}]))

    def test_combined_forecast_adds_the_campuses_up(self):
        combined = combined_forecast([
            {"campus": "Main", "next_attendees": 60, "low": 50, "high": 70, "last": 55, "next_groups": 5, "vehicles": [{"type": "Van", "count": 3}]},
            {"campus": "North", "next_attendees": 40, "low": 35, "high": 45, "last": 45, "next_groups": 5, "vehicles": [{"type": "Van", "count": 1}, {"type": "Car", "count": 2}]},
        ])
        self.assertEqual((combined["campus"], combined["next_attendees"], combined["low"], combined["high"], combined["last"]), (ALL_CAMPUSES_LABEL, 100, 85, 115, 100))
        self.assertEqual((combined["next_groups"], combined["avg_group"], combined["slope"], combined["campus_count"]), (10, 10.0, 0, 2))
        self.assertEqual(combined["vehicles"], [{"type": "Van", "count": 4}, {"type": "Car", "count": 2}])


@skipUnless(HAS_SKLEARN, "scikit-learn not installed")
class EveryCampusForecastTests(SimpleTestCase):
    def test_every_campus_gets_a_forecast_and_all_campuses_comes_first(self):
        cards = forecast_cards(build_insights(steady_history(["Main", "North", "South"]), THIS_MONDAY)["insights"])
        self.assertEqual(cards[0]["id"], "forecast-all-campuses")
        self.assertEqual({card["data"]["campus"] for card in cards}, {ALL_CAMPUSES_LABEL, "Main", "North", "South"})
        per_campus_expected = sum(card["data"]["expected"] for card in cards[1:])
        self.assertEqual(cards[0]["data"]["expected"], per_campus_expected)
        self.assertEqual(cards[0]["action"]["filter"], {})
        self.assertIn("Adds up the forecasts of 3 campuses.", cards[0]["detail"])

    def test_cards_keep_the_same_fields(self):
        cards = forecast_cards(build_insights(steady_history(["Main", "North"]), THIS_MONDAY)["insights"])
        for card in cards:
            self.assertEqual(set(card), {"id", "kind", "severity", "title", "detail", "action", "data"})

    def test_single_campus_viewer_sees_only_their_campus(self):
        cards = forecast_cards(build_insights(steady_history(["North"]), THIS_MONDAY)["insights"])
        self.assertEqual([card["id"] for card in cards], ["forecast-North"])


class ReportsAppTests(SimpleTestCase):
    def test_recommendations_follow_the_campus_filter(self):
        self.assertIn("modelRecs(insightsForCampus(data.insights, scope.campus), role, pending)", source_of("components/Recommendations.tsx"))
        checks = source_of("lib/checks.ts")
        self.assertIn("export const ALL_CAMPUSES_LABEL = 'All campuses';", checks)
        self.assertIn(f'ALL_CAMPUSES_LABEL = "{ALL_CAMPUSES_LABEL}"', (PROJECT_ROOT / "ops_reports" / "insights.py").read_text(encoding="utf-8"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_27.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = source_of("data/releases.ts")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
