"""Release 1.24.84: Phone screens."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class PhoneLayoutTests(SimpleTestCase):
    def test_every_react_table_has_a_phone_card_layout(self):
        self.assertIn("setFlag(table, 'data-cards'", source("ops_reports", "frontend", "src", "components", "RowDetails.tsx"))
        styles = source("ops_reports", "frontend", "src", "styles.css")
        self.assertIn('table[data-cards="on"] thead{position:absolute', styles)
        self.assertIn(".carousel,.carousel.strip{grid-auto-flow:row", styles)

    def test_old_pages_keep_details_and_titles_inside_the_screen(self):
        theme = source("static", "css", "cargo-theme.css")
        self.assertIn(".detail-grid { grid-template-columns: minmax(0, 1fr) !important; }", theme)
        self.assertIn(".header-top { flex-wrap: wrap !important;", theme)

    def test_accounting_cards_skip_header_icons(self):
        self.assertIn("function columnNameOf(headerCell)", source("static", "js", "table-cards.js"))
        self.assertIn("table.cargo-table-cards tbody td::before { position: static;", source("static", "css", "table-cards.css"))


class AccountingPagePolicyTests(TestCase):
    def test_only_the_accounting_page_may_evaluate_scripts(self):
        self.assertIn("'unsafe-eval'", self.client.get("/accounting/")["Content-Security-Policy"])
        self.assertNotIn("'unsafe-eval'", self.client.get("/login/")["Content-Security-Policy"])



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_85.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
