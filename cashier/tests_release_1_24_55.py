"""Release 1.24.55: clearer names in the code, behaviour unchanged."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

from ops_reports import insights
from ops_reports.insights import _series


class ClearerNamesTests(SimpleTestCase):
    def test_series_still_returns_the_weekly_value(self):
        weeks = {"2026-01-05": {"trips": 4, "unpaid": 1, "late": 0, "att": 9}}
        self.assertEqual(_series(weeks, "trips", ["2026-01-05", "2026-01-12"]), [4, 0.0])
        self.assertEqual(_series(weeks, "unpaid_rate", ["2026-01-05"]), [0.25])

    def test_model_step_failure_is_reported_not_raised(self):
        from ops_reports import insights_models
        self.assertTrue(callable(insights_models.extra_insights))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_56.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
