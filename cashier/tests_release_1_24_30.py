"""Release 1.24.30: the Menu button sits at the right end of the page header."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
TEMPLATE_FOLDER = PROJECT_ROOT / "templates"


def template_of(relative_path):
    return (TEMPLATE_FOLDER / relative_path).read_text(encoding="utf-8")


class MenuPlacementTests(TestCase):
    def test_menu_comes_after_every_other_header_button_on_the_pastor_page(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        pastor = get_user_model().objects.create_user(email="pastor@example.org", password="correct-horse-battery", type="PTR", campus=campus)
        self.client.force_login(pastor)
        page = self.client.get(reverse("approvals")).content.decode()
        menu_at = page.index('id="cargo-menu-open"')
        for earlier_button in ("cashier-table#refresh", 'data-cashier-table-target="btntripapprovals"', 'data-cashier-table-target="btnaccountapprovals"', 'data-cashier-table-target="btnreports"'):
            self.assertLess(page.index(earlier_button), menu_at, earlier_button)
        selections = page[page.index('id="header-selections"'):menu_at]
        self.assertIn("</div>", selections[selections.index('data-cashier-table-target="btnreports"'):])

    def test_menu_is_the_last_thing_in_the_cashier_and_accounting_headers(self):
        for template_name in ("cashier_list.html", "Accountant/index.html"):
            template = template_of(template_name)
            after_menu = template[template.index("partials/page_actions.html") + len("partials/page_actions.html' %}"):]
            self.assertEqual(after_menu.split("</div>")[0].strip(), "", template_name)

    def test_menu_is_pushed_right_and_its_list_lines_up_with_the_right_edge(self):
        partial = template_of("partials/page_actions.html")
        self.assertIn("justify-content: flex-end; vertical-align: middle; margin-left: auto; }", partial)
        self.assertIn(".cargo-menu-panel { position: absolute; top: calc(100% + 6px); right: 0;", partial)
        self.assertIn("panel.style.right = '0px';", partial)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        self.assertEqual(settings.APP_VERSION, "1.24.30")
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
