"""Release 1.24.61: one heading size and one field style on every page."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


class StandardSizesTests(SimpleTestCase):
    def test_records_headings_no_longer_set_their_own_size(self):
        records = (SOURCE / "pages" / "Records.tsx").read_text(encoding="utf-8")
        self.assertNotIn("<h2 style={{ fontSize: 19 }}", records)

    def test_search_and_table_filters_share_one_field_style(self):
        styles = (SOURCE / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".search{padding:9px 12px;border:1px solid var(--line);border-radius:8px", styles)
        self.assertIn(".tf select,.tf input,.tf .combobox>input[role=combobox]{padding:9px 12px;border:1px solid var(--line);border-radius:8px", styles)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_62.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
