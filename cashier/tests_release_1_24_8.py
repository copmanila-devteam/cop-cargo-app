"""Release 1.24.8: the reports app sidebar collapses to icons and expands with labels; no hamburger menu on phones."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_SOURCE = PROJECT_ROOT / "ops_reports" / "frontend" / "src"


class CollapsibleSidebarSourceTests(SimpleTestCase):
    def source(self, relative_path):
        return (FRONTEND_SOURCE / relative_path).read_text(encoding="utf-8")

    def test_sidebar_has_one_button_that_collapses_and_expands(self):
        sidebar = self.source("components/Sidebar.tsx")
        self.assertIn("'Collapse menu to icons' : 'Expand menu with labels'", sidebar)
        self.assertIn("className={`side${isExpanded ? '' : ' collapsed'}", sidebar)
        self.assertNotIn("menu-open", sidebar)  # the hamburger drawer is gone

    def test_every_link_keeps_a_name_when_only_icons_show(self):
        sidebar = self.source("components/Sidebar.tsx")
        self.assertIn("title={labelOf(value)} aria-label={labelOf(value)}", sidebar)
        self.assertIn('<span className="nav-label">{labelOf(value)}</span>', sidebar)

    def test_browser_tests_still_find_the_links(self):
        """e2e/test_role_pages.py reads the pages from 'nav.side .nav a'."""
        sidebar = self.source("components/Sidebar.tsx")
        self.assertIn('<div className="nav">', sidebar)
        self.assertIn("nav.side .nav a", (PROJECT_ROOT / "e2e" / "test_role_pages.py").read_text(encoding="utf-8"))

    def test_styles_cover_the_icon_rail_and_the_phone_overlay(self):
        styles = self.source("styles.css")
        # Release 1.24.64: the column follows the menu's own width, because old phones do not support CSS :has().
        self.assertIn(".app{grid-template-columns:auto minmax(0,1fr)}", styles)
        self.assertIn(".side.collapsed{width:80px}", styles)
        self.assertIn(".side.collapsed .nav-label", styles)
        self.assertIn(".app .side:not(.collapsed){position:fixed", styles)
        self.assertNotIn(".side.menu-open", styles)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_9.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
