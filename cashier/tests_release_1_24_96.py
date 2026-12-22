"""Release 1.24.96: Drill-downs readable on phones."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class PhoneDrillDownTests(SimpleTestCase):
    def test_drill_downs_have_phone_rules(self):
        self.assertIn('className="drill-table"', source("ops_reports", "frontend", "src", "components", "CampusTable.tsx"))
        styles = source("ops_reports", "frontend", "src", "styles.css")
        self.assertIn("tr.drill-row.depth-2{margin-left:36px", styles)
        self.assertIn(".disb .row .pc{display:block", styles)
        self.assertIn("box-sizing:border-box;min-width:0", styles)
        self.assertIn("markTitleEchoes", source("ops_reports", "frontend", "src", "components", "TitleEcho.tsx"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_97.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
