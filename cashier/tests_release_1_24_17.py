"""Release 1.24.17: Pastor, Cashier and Accounting pages fit a phone (table rows become cards)."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
ROLE_PAGES = (("PTR", "/approvals_list/"), ("PTR", "/leaders/approvals_list/"), ("PTR", "/approval-history/"), ("FI", "/?classic=1"))


def read_source(*path_parts):
    return PROJECT_ROOT.joinpath(*path_parts).read_text(encoding="utf-8")


class PhoneLayoutOnRolePagesTests(TestCase):
    def test_pastor_and_cashier_pages_load_the_card_layout(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        for index, (user_type, url) in enumerate(ROLE_PAGES):
            user = get_user_model().objects.create_user(email=f"person{index}@example.org", password="correct-horse", type=user_type, campus=campus)
            self.client.force_login(user)
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            page = response.content.decode()
            head = page[:page.index("</head>")]
            self.assertIn('<link rel="stylesheet" href="/static/css/table-cards.css">', head, url)
            self.assertIn('<script src="/static/js/table-cards.js" defer></script>', head, url)
            self.assertIn('name="viewport" content="width=device-width, initial-scale=1.0"', head, url)

    def test_accounting_templates_load_it_too(self):
        for template_parts in (("templates", "Accountant", "base.html"), ("templates", "Accountant", "index.html")):
            self.assertIn("css/table-cards.css", read_source(*template_parts), "/".join(template_parts))

    def test_leader_pages_are_not_changed_by_it(self):
        self.assertNotIn("table-cards", read_source("templates", "base.html"))


class CardLayoutFilesTests(SimpleTestCase):
    def test_static_files_are_found_by_collectstatic(self):
        for static_path in ("css/table-cards.css", "js/table-cards.js"):
            self.assertIsNotNone(finders.find(static_path), static_path)

    def test_every_rule_applies_to_phones_only(self):
        styles = read_source("static", "css", "table-cards.css")
        without_comments = re.sub(r"/\*.*?\*/", "", styles, flags=re.S).strip()
        blocks = [block for block in re.split(r"(?m)^(?=@media)", without_comments) if block.strip()]
        self.assertTrue(blocks)
        for block in blocks:
            self.assertTrue(block.startswith("@media (max-width: 767.98px) {"), block[:60])

    def test_cards_show_the_column_name_and_buttons_fit_a_thumb(self):
        styles = read_source("static", "css", "table-cards.css")
        self.assertIn("content: attr(data-label);", styles)
        self.assertIn("min-height: 44px;", styles)
        self.assertIn("overflow-x: hidden;", styles)

    def test_labels_are_refreshed_when_rows_change_without_looping(self):
        script = read_source("static", "js", "table-cards.js")
        self.assertIn("new MutationObserver(relabelSoon).observe(document.body, { childList: true, subtree: true });", script)
        self.assertNotIn("attributes: true", script)
        self.assertIn("if (row.cells.length !== columnNames.length) return;", script)

    def test_reports_app_records_page_uses_cards_on_a_phone(self):
        records_page = read_source("ops_reports", "frontend", "src", "pages", "Records.tsx")
        self.assertEqual(records_page.count("<CardTables>"), 2)
        styles = read_source("ops_reports", "frontend", "src", "styles.css")
        self.assertIn(".card-tables{display:contents}", styles)
        self.assertIn(".card-tables td::before{content:attr(data-label)", styles)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_18.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
