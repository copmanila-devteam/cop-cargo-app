"""Release 1.24.59: the View button sits in the last column, on the right."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


class ViewOnTheRightTests(SimpleTestCase):
    def test_manage_data_puts_action_last_and_left_aligns_text(self):
        page = (SOURCE / "pages" / "ManageData.tsx").read_text(encoding="utf-8")
        self.assertLess(page.index('Added</Th>'), page.index('<th className="l end">Action</th>'))
        self.assertIn('className="named-cards"', page)

    def test_people_table_puts_action_last(self):
        panel = (SOURCE / "components" / "PermissionsPanel.tsx").read_text(encoding="utf-8")
        self.assertLess(panel.index('<th className="l">Permissions</th>'), panel.index('<th className="l end">Action</th>'))

    def test_phone_shows_cards_and_hides_the_table(self):
        styles = (SOURCE / "styles.css").read_text(encoding="utf-8")
        self.assertIn(".named-table-wrap{display:none}.named-cards{display:block}", styles)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_60.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
