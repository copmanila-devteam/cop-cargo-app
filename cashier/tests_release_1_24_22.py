"""Release 1.24.22: a person who is both Pastor and Cashier can switch between the two views."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from cashier.access import other_role_views, role_views_for
from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.models import RolePermission, UserPermission

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
PASTOR_PAGES = ("/approvals_list/", "/leaders/approvals_list/", "/approval-history/")
CASHIER_PAGE = "/?classic=1"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


class TwoRolePersonTests(TestCase):
    def setUp(self):
        cache.clear()
        self.pastor = make_user("pastor@example.org", "PTR")
        self.cashier = make_user("cashier@example.org", "FI")
        self.pastor_and_cashier = make_user("both@example.org", "PTR")
        UserPermission.objects.create(user=self.pastor_and_cashier, permission="release_vouchers", allowed=True)
        self.cashier_and_pastor = make_user("both2@example.org", "FI")
        UserPermission.objects.create(user=self.cashier_and_pastor, permission="approve_bookings", allowed=True)

    def test_views_a_person_may_open(self):
        keys = lambda user: [view["key"] for view in role_views_for(user)]
        self.assertEqual(keys(self.pastor), ["pastor"])
        self.assertEqual(keys(self.cashier), ["cashier"])
        self.assertEqual(keys(self.pastor_and_cashier), ["pastor", "cashier"])
        self.assertEqual(keys(self.cashier_and_pastor), ["pastor", "cashier"])
        self.assertEqual(keys(make_user("leader@example.org", "LE", is_active_leader=True)), [])

    def test_a_role_wide_setting_does_not_make_everyone_a_two_role_person(self):
        RolePermission.objects.create(role="FI", permission="approve_bookings", allowed=True)
        self.assertEqual([view["key"] for view in role_views_for(self.cashier)], ["cashier"])

    def test_a_personal_no_takes_the_second_view_away(self):
        UserPermission.objects.filter(user=self.pastor_and_cashier).update(allowed=False)
        self.assertEqual([view["key"] for view in role_views_for(self.pastor_and_cashier)], ["pastor"])

    def test_switch_button_names_the_view_the_person_is_not_on(self):
        for page in PASTOR_PAGES:
            self.assertEqual([view["label"] for view in other_role_views(self.pastor_and_cashier, page)], ["Cashier view"], page)
        self.assertEqual([view["label"] for view in other_role_views(self.pastor_and_cashier, "/")], ["Pastor view"])
        self.assertEqual(other_role_views(self.pastor, "/approvals_list/"), [])
        self.assertEqual(other_role_views(self.cashier, "/"), [])

    def test_two_role_person_opens_both_views_and_sees_the_switch_button(self):
        for person in (self.pastor_and_cashier, self.cashier_and_pastor):
            self.client.force_login(person)
            # Leader account approvals follow their own permission, so a Cashier given only the bookings permission does not get that page.
            for page in (PASTOR_PAGES if person.type == "PTR" else ("/approvals_list/", "/approval-history/")):
                response = self.client.get(page)
                self.assertEqual(response.status_code, 200, f"{person.email} {page}")
                self.assertContains(response, f'<a href="{CASHIER_PAGE}" class="cargo-action cargo-action-primary">Switch to Cashier view</a>')
                self.assertNotContains(response, "Switch to Pastor view")
            response = self.client.get(CASHIER_PAGE)
            self.assertEqual(response.status_code, 200, person.email)
            self.assertContains(response, '<a href="/approvals_list/" class="cargo-action cargo-action-primary">Switch to Pastor view</a>')
            self.assertNotContains(response, "Switch to Cashier view")

    def test_leader_account_approvals_need_their_own_permission(self):
        self.client.force_login(self.cashier_and_pastor)
        self.assertEqual(self.client.get("/leaders/approvals_list/").status_code, 403)
        UserPermission.objects.create(user=self.cashier_and_pastor, permission="approve_accounts", allowed=True)
        self.assertEqual(self.client.get("/leaders/approvals_list/").status_code, 200)

    def test_one_role_people_see_no_switch_button_and_cannot_open_the_other_view(self):
        self.client.force_login(self.pastor)
        self.assertNotContains(self.client.get("/approvals_list/"), "Switch to ")
        self.assertEqual(self.client.get(CASHIER_PAGE).status_code, 302)  # the portal address sends a Pastor to their own home
        self.client.force_login(self.cashier)
        self.assertNotContains(self.client.get(CASHIER_PAGE), "Switch to ")
        self.assertEqual(self.client.get("/approvals_list/").status_code, 403)

    def test_reports_app_is_told_which_views_the_person_has(self):
        self.client.force_login(self.pastor_and_cashier)
        viewer = self.client.get("/reports/api/records/").json()["viewer"]
        self.assertEqual(viewer["role_views"], [{"key": "pastor", "label": "Pastor view", "url": "/approvals_list/"}, {"key": "cashier", "label": "Cashier view", "url": "/?classic=1"}])
        self.client.force_login(self.pastor)
        self.assertEqual([view["key"] for view in self.client.get("/reports/api/records/").json()["viewer"]["role_views"]], ["pastor"])

    def test_reports_menu_lists_both_views_for_a_two_role_person(self):
        sidebar = (FRONTEND_FOLDER / "src" / "components" / "Sidebar.tsx").read_text(encoding="utf-8")
        self.assertIn("const twoRoleViews = (VIEWER?.role_views?.length ?? 0) > 1 ? VIEWER?.role_views ?? [] : [];", sidebar)
        self.assertIn("{twoRoleViews.map(roleView => (", sidebar)
        self.assertIn("portalPages.length && !twoRoleViews.length ? portalLinkFor(VIEWER) : null", sidebar)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_23.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
