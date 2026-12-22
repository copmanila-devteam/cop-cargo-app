"""Release 1.24.70: one table look across Operations Intelligence."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


class TableLookTests(SimpleTestCase):
    def test_rows_end_with_a_view_button_under_an_action_heading(self):
        styles = (Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src" / "styles.css").read_text(encoding="utf-8")
        self.assertIn('content:"Action"', styles)
        self.assertIn('tr[data-rd-row]::after{content:"Expand"', styles)
        self.assertNotIn("View \\203A", styles)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_71.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
