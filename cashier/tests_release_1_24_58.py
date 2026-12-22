"""Release 1.24.58: Manage data shows one View button under an Action heading and names rows by email."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


class ManageDataTableTests(SimpleTestCase):
    def test_table_opts_out_of_row_details_and_has_an_action_heading(self):
        page = (SOURCE / "pages" / "ManageData.tsx").read_text(encoding="utf-8")
        self.assertIn('<table data-row-details="off" className="named-table">', page)
        self.assertIn('<th className="l end">Action</th>', page)
        self.assertIn("Expand ${rowNameOf(table, row)}", page)

    def test_window_title_names_the_row(self):
        form = (SOURCE / "components" / "RowForm.tsx").read_text(encoding="utf-8")
        self.assertIn("rowNameOf(table, row)", form)
        self.assertIn("row.text.email", (SOURCE / "lib" / "api.ts").read_text(encoding="utf-8"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_59.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
