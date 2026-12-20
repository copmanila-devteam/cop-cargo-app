"""Release 1.24.16: Leader pages get the same collapsible icon sidebar as Operations Intelligence."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
LEADER_PAGES = {"cashier_entry": "Trip", "manage-attendees": "Manage Members", "vouchers-list": "Vouchers", "booking-history": "Trip History"}


def read_source(*path_parts):
    return PROJECT_ROOT.joinpath(*path_parts).read_text(encoding="utf-8")


class LeaderSidebarTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        leader = get_user_model().objects.create_user(email="leader@example.org", password="correct-horse", type="LE", campus=campus, is_active_leader=True)
        self.client.force_login(leader)

    def page(self, url_name):
        response = self.client.get(reverse(url_name))
        self.assertEqual(response.status_code, 200, url_name)
        return response.content.decode()

    def test_every_leader_page_has_the_side_menu_and_no_top_menu(self):
        for url_name in LEADER_PAGES:
            page = self.page(url_name)
            for expected in ('<aside class="leader-side" id="leader-side"', 'id="leader-side-toggle"', 'id="leader-side-backdrop"', "css/leader-sidebar.css", "js/leader-sidebar.js"):
                self.assertIn(expected, page, f"{url_name}: {expected}")
            for removed in ("navbar-toggler", 'id="navbarNav"', "navbar-expand-lg"):
                self.assertNotIn(removed, page, f"{url_name}: {removed}")

    def test_menu_lists_every_page_with_an_icon_a_name_and_a_tooltip(self):
        page = self.page("manage-attendees")
        menu = page[page.index('<nav class="leader-nav"'):page.index("</nav>")]
        for url_name, label in LEADER_PAGES.items():
            link = re.search(rf'<a class="leader-nav-link[^"]*" href="{re.escape(reverse(url_name))}" title="{label}" aria-label="{label}"[^>]*>\s*<svg aria-hidden="true"[^>]*>.*?</svg>\s*<span class="leader-nav-label">{label}</span>', menu, re.S)
            self.assertIsNotNone(link, label)

    def test_only_the_open_page_is_marked(self):
        for url_name, label in LEADER_PAGES.items():
            page = self.page(url_name)
            marked = re.findall(r'<a class="leader-nav-link on" href="[^"]*" title="([^"]*)" aria-label="[^"]*" aria-current="page">', page)
            self.assertEqual(marked, [label], url_name)

    def test_logout_still_posts_and_clears_the_trip_draft(self):
        page = self.page("cashier_entry")
        logout = page[page.index('id="logout-form"') - 120:page.index("</aside>")]
        self.assertIn(f'action="{reverse("logout-cargo")}" method="post"', logout)
        self.assertIn("csrfmiddlewaretoken", logout)
        self.assertIn("indexedDB.deleteDatabase('cop-cargo-drafts')", logout)
        self.assertEqual(page.count('id="logout-form"'), 1)

    def test_remembered_choice_is_applied_before_the_page_is_drawn(self):
        page = self.page("booking-history")
        head = page[:page.index("</head>")]
        self.assertIn("localStorage.getItem('cargo-sidebar')", head)
        self.assertIn("classList.add('leader-side-collapsed')", head)
        self.assertLess(page.index("</aside>"), page.index('<script src="/static/js/leader-sidebar.js"'))


class LeaderSidebarFilesTests(SimpleTestCase):
    def test_static_files_are_found_by_collectstatic(self):
        for static_path in ("css/leader-sidebar.css", "js/leader-sidebar.js"):
            self.assertIsNotNone(finders.find(static_path), static_path)

    def test_same_remembered_choice_and_phone_width_as_the_reports_app(self):
        menu_script = read_source("static", "js", "leader-sidebar.js")
        reports_sidebar_state = read_source("ops_reports", "frontend", "src", "lib", "sidebarState.ts")
        for shared_value in ("'cargo-sidebar'", "'(max-width:780px)'"):
            self.assertIn(shared_value, menu_script)
            self.assertIn(shared_value, reports_sidebar_state)
        self.assertIn("if (!isPhoneScreen()) saveChoice(expanded);", menu_script)

    def test_collapsed_menu_hides_names_and_respects_reduced_motion(self):
        styles = read_source("static", "css", "leader-sidebar.css")
        self.assertIn("html.leader-side-collapsed .leader-nav-label { display: none; }", styles)
        self.assertIn("@media (prefers-reduced-motion: reduce)", styles)
        self.assertIn("@media (max-width: 780px)", styles)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_17.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
