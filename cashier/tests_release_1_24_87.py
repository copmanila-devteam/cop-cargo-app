"""Release 1.24.87: Full screen viewer."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class FullScreenViewerTests(SimpleTestCase):
    def test_every_page_with_pictures_loads_the_viewer(self):
        for parts in (("ops_reports", "frontend", "index.html"), ("templates", "base.html"), ("templates", "Pastor", "base.html"),
                      ("templates", "cashier_list.html"), ("templates", "Accountant", "base.html")):
            self.assertIn("media-viewer.js", source(*parts), parts)

    def test_graphs_and_photos_can_be_opened(self):
        for name in ("AttendanceChart", "SignInCharts"):
            self.assertIn('data-full-screen="previous"', source("ops_reports", "frontend", "src", "components", f"{name}.tsx"))
        self.assertIn("<img data-full-screen", source("ops_reports", "frontend", "src", "components", "ProofModal.tsx"))
        self.assertIn("View only", source("static", "js", "media-viewer.js"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_88.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
