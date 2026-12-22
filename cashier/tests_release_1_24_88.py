"""Release 1.24.88: Week columns, menu and spacing."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class ViewerAndLayoutTests(SimpleTestCase):
    def test_viewer_style_sheet_is_outside_the_app_root(self):
        head, body = source("ops_reports", "frontend", "index.html").split("</head>")
        self.assertIn("/static/css/media-viewer.css", head)
        self.assertIn("/static/js/media-viewer.js", head)
        self.assertNotIn("media-viewer", body)

    def test_change_has_its_own_column_and_open_page_is_green(self):
        self.assertIn('className="wk-head"', source("ops_reports", "frontend", "src", "components", "WeeklyTrend.tsx"))
        self.assertIn(".nav a.on{background:var(--accent);color:#fff}", source("ops_reports", "frontend", "src", "styles.css"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_89.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
