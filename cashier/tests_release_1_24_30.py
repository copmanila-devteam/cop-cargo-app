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


class OneWayToAskForHelpTests(TestCase):
    """Leaders report an issue inside CarGO. Everyone else raises a ticket to IT. Nobody is offered both."""

    def setUp(self):
        self.campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def page_for(self, user_type, url, **extra_fields):
        person = get_user_model().objects.create_user(email=f"{user_type.lower()}-{len(url)}@example.org", password="correct-horse-battery", type=user_type, campus=self.campus, **extra_fields)
        self.client.force_login(person)
        return self.client.get(url, follow=True).content.decode()

    def test_pastor_and_cashier_menus_offer_the_ticket_only(self):
        for user_type, url in (("PTR", "/approvals_list/"), ("FI", "/?classic=1")):
            page = self.page_for(user_type, url)
            menu = page[page.index('id="cargo-menu-panel"'):]
            menu = menu[:menu.index("</form>")]
            self.assertEqual(menu.count(f'href="{settings.IT_REQUEST_FORM_URL}" target="_blank" rel="noopener noreferrer" class="cargo-action">Raise a Ticket to IT</a>'), 1, url)
            for second_way in ("Report an issue", "Report a problem", "cargo-menu-report-problem"):
                self.assertNotIn(second_way, menu, url)
            self.assertNotIn('id="report-problem-dialog"', page, url)

    def test_leader_pages_offer_the_in_app_report_only(self):
        page = self.page_for("LE", reverse("manage-attendees"), is_active_leader=True)
        self.assertEqual(page.count('id="report-problem-open"'), 1)
        self.assertNotIn("Raise a Ticket to IT", page)
        self.assertNotIn(settings.IT_REQUEST_FORM_URL, page)

    def test_sign_in_help_gives_staff_the_ticket_and_leaders_the_report(self):
        guide = template_of("partials/login_help.html")
        staff_step = guide[guide.index('data-login-help-step="staff"'):].split("</div>")[0]
        leader_step = guide[guide.index('data-login-help-step="leader"'):].split("</div>")[0]
        self.assertIn("Raise a Ticket to IT</a>", staff_step)
        self.assertNotIn("Report a problem", staff_step)
        self.assertIn("data-login-help-report>Report an issue</button>", leader_step)  # renamed in 1.24.33
        self.assertNotIn("Raise a Ticket", leader_step)

    def test_reports_app_names_the_link_for_what_it_does(self):
        source = FRONTEND_FOLDER / "src"
        self.assertIn("label: 'Raise a Ticket to IT'", (source / "routes.ts").read_text(encoding="utf-8"))
        self.assertIn(">Raise a Ticket to IT</a>", (source / "components" / "AppFooter.tsx").read_text(encoding="utf-8"))
        self.assertIn("value === 'reportissue' ? IT_REQUEST_FORM_URL", (source / "components" / "Sidebar.tsx").read_text(encoding="utf-8"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_32.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
