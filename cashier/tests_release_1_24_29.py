"""Release 1.24.29: approval wording, Account approvals, page menu with Log out, account pop-up on the collapsed side menu."""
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
SOURCE_FOLDER = FRONTEND_FOLDER / "src"
TEMPLATE_FOLDER = PROJECT_ROOT / "templates"
PASSWORD = "correct-horse-battery"


def source_of(relative_path):
    return (SOURCE_FOLDER / relative_path).read_text(encoding="utf-8")


def template_of(relative_path):
    return (TEMPLATE_FOLDER / relative_path).read_text(encoding="utf-8")


class ApprovalWordingTests(SimpleTestCase):
    def test_no_answer_calls_a_trip_or_an_account_a_cashier_entry(self):
        views = (PROJECT_ROOT / "cashier" / "views.py").read_text(encoding="utf-8")
        for old_wording in ("Cashier entry approved successfully.", "Cashier entry is already rejected.", "Request rejected successfully"):
            self.assertNotIn(old_wording, views)
        for new_wording in ("'Trip approved successfully.'", "'Trip rejected successfully.'", "'Leader account approved successfully.'", "'Leader account rejected successfully.'"):
            self.assertEqual(views.count(new_wording), 1, new_wording)

    def test_trip_wording_sits_in_the_trip_views_and_account_wording_in_the_account_views(self):
        views = (PROJECT_ROOT / "cashier" / "views.py").read_text(encoding="utf-8")
        self.assertLess(views.index("'Trip approved successfully.'"), views.index("'Leader account approved successfully.'"))
        account_approval = views.index("'Leader account approved successfully.'")
        self.assertIn("leader_account.is_active_leader = True", views[account_approval - 900:account_approval])
        account_rejection = views.index("'Leader account rejected successfully.'")
        self.assertIn("account.is_active_leader = False", views[account_rejection - 400:account_rejection])

    def test_reports_app_names_the_windows_and_the_tab(self):
        records = source_of("pages/Records.tsx")
        for expected in ("'Trip rejection' : 'Trip approval'", "'Leader rejection' : 'Leader approval'", "Account approvals</h2>"):
            self.assertIn(expected, records)
        self.assertIn("leaders: 'Account approvals'", source_of("lib/roles.ts"))
        self.assertNotIn("Leader approvals</h2>", records)


class PageMenuTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.pastor = get_user_model().objects.create_user(email="pastor@example.org", password=PASSWORD, type="PTR", campus=campus, first_name="Paul", last_name="Reyes")

    def test_pastor_page_has_one_menu_with_the_person_and_log_out(self):
        self.client.force_login(self.pastor)
        page = self.client.get(reverse("approvals")).content.decode()
        self.assertEqual(page.count('id="cargo-menu-open"'), 1)
        menu = page[page.index('id="cargo-menu-panel"'):page.index("</span>", page.index('id="cargo-menu-panel"') + 2000)]
        for expected in ("<b>Paul Reyes</b>", "pastor@example.org", "Campus Main", ">View reports</a>", ">Report an issue</a>", 'id="cargo-menu-report-problem"', ">Log out</button>"):
            self.assertIn(expected, menu)
        self.assertIn(f'action="{reverse("logout-cargo")}" method="post"', menu)
        self.assertIn("csrfmiddlewaretoken", menu)
        self.assertEqual(page.count(f'action="{reverse("logout-cargo")}"'), 1)

    def test_menu_starts_closed_and_the_report_dialog_is_still_on_the_page(self):
        self.client.force_login(self.pastor)
        page = self.client.get(reverse("approvals")).content.decode()
        self.assertIn('id="cargo-menu-panel" hidden', page)
        self.assertIn('aria-expanded="false" aria-controls="cargo-menu-panel"', page)
        self.assertIn('id="report-problem-dialog"', page)

    def test_the_three_original_pages_no_longer_carry_their_own_logout_button(self):
        for template_name in ("Pastor/base.html", "cashier_list.html", "Accountant/index.html"):
            template = template_of(template_name)
            self.assertNotIn("logout-cargo", template, template_name)
            self.assertIn("partials/page_actions.html", template, template_name)


class SideMenuAccountTests(SimpleTestCase):
    def test_initials_open_an_account_window_with_log_out_when_the_menu_is_small(self):
        sidebar = source_of("components/Sidebar.tsx")
        for expected in ('aria-label="Your account" aria-expanded={showsAccountWindow}', "const showsAccountWindow = isAccountOpen && !isExpanded;",
                         '<div className="account-window" role="dialog"', '<button type="submit" className="account-logout">Log out</button>', "event.key === 'Escape'"):
            self.assertIn(expected, sidebar)

    def test_names_wrap_and_are_smaller(self):
        self.assertIn(".app .side .me .who b{font-size:12px;line-height:1.3;white-space:normal;", source_of("styles.css"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_30.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = source_of("data/releases.ts")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
