"""Release 1.24.85: Pastor export."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES
from datetime import date
from cashier.calendar_weeks import export_period_title


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class PastorExportTests(SimpleTestCase):
    def test_file_title_shows_the_calendar_week(self):
        self.assertEqual(export_period_title(date(2026, 12, 7), date(2026, 12, 13)), "2026 - CW50")
        self.assertEqual(export_period_title(date(2026, 12, 1), date(2026, 12, 31)), "2026 - CW49-CW53 (2026-12-01 to 2026-12-31)")

    def test_export_buttons_use_the_pastor_sheet(self):
        app = source("ops_reports", "frontend", "src", "App.tsx")
        self.assertEqual(app.count("<ExportButton "), 2)
        self.assertIn('action="/approval-history/"', source("ops_reports", "frontend", "src", "components", "ExportButton.tsx"))
        self.assertNotIn("PeriodExportForm", source("ops_reports", "frontend", "src", "pages", "Records.tsx"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_86.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
