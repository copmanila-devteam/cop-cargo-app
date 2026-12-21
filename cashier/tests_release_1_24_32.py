"""Release 1.24.32: row details panel on every table, combo boxes with solid text, campus on Create an Account."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

FRONTEND_FOLDER = Path(settings.BASE_DIR) / "ops_reports" / "frontend"


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_33.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        versions = [release["version"] for release in RELEASES]
        self.assertEqual(versions[versions.index("1.24.32") + 1], "1.24.31")
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
