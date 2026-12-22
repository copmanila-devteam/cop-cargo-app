"""Release 1.24.102: Report window closes after sending."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class ReportWindowAndPopupButtonTests(SimpleTestCase):
    def test_report_window_closes_after_sending(self):
        script = source("static", "js", "report-problem.js")
        self.assertIn("dialog.close();", script[script.index("function sendReport"):])
        self.assertIn("showSentNotice(", script)

    def test_popup_buttons_are_readable(self):
        self.assertIn(".toast .btn.ghost{background:transparent", source("ops_reports", "frontend", "src", "styles.css"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_103.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
