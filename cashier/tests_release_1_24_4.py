"""Release 1.24.4: a permission shared with one person opens the other role's pages; Live board and Service roster follow today."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase

from cashier.access import may_open_role_page
from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.models import RolePermission, UserPermission
from ops_reports.permissions import has_personal_grant

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_SOURCE = PROJECT_ROOT / "ops_reports" / "frontend" / "src"
CASHIER_DESK_URL = "/?classic=1"
TRIP_APPROVALS_URL = "/approvals_list/"
TRIP_APPROVALS_DATA_URL = "/api/list/"
APPROVAL_HISTORY_URL = "/approval-history/"
LEADER_APPROVALS_URL = "/leaders/approvals_list/"
NO_ACCESS = 403


def make_user(email, user_type):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus)


def share_permission(user, permission_code):
    UserPermission.objects.create(user=user, permission=permission_code, allowed=True)


class SharedPermissionPageTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_pastor_given_voucher_release_opens_the_cashier_desk(self):
        pastor = make_user("pastor@example.org", "PTR")
        self.client.force_login(pastor)
        self.assertEqual(self.client.get(CASHIER_DESK_URL).status_code, 302)  # not shared yet: sent to the Pastor's own home
        share_permission(pastor, "release_vouchers")
        self.assertEqual(self.client.get(CASHIER_DESK_URL).status_code, 200)

    def test_cashier_given_booking_approvals_opens_the_approval_pages(self):
        cashier = make_user("cashier@example.org", "FI")
        self.client.force_login(cashier)
        for url in (TRIP_APPROVALS_URL, TRIP_APPROVALS_DATA_URL, APPROVAL_HISTORY_URL):
            with self.subTest(url=url, shared=False):
                self.assertEqual(self.client.get(url).status_code, NO_ACCESS)
        share_permission(cashier, "approve_bookings")
        for url in (TRIP_APPROVALS_URL, TRIP_APPROVALS_DATA_URL, APPROVAL_HISTORY_URL):
            with self.subTest(url=url, shared=True):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(LEADER_APPROVALS_URL).status_code, NO_ACCESS)  # a different permission

    def test_cashier_given_account_approvals_opens_leader_approvals(self):
        cashier = make_user("cashier2@example.org", "FI")
        share_permission(cashier, "approve_accounts")
        self.client.force_login(cashier)
        self.assertEqual(self.client.get(LEADER_APPROVALS_URL).status_code, 200)

    def test_home_roles_keep_their_pages(self):
        self.client.force_login(make_user("pastor2@example.org", "PTR"))
        for url in (TRIP_APPROVALS_URL, TRIP_APPROVALS_DATA_URL, APPROVAL_HISTORY_URL, LEADER_APPROVALS_URL):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(make_user("cashier3@example.org", "FI"))
        self.assertEqual(self.client.get(CASHIER_DESK_URL).status_code, 200)

    def test_a_refused_personal_setting_or_a_role_setting_does_not_open_the_page(self):
        accountant = make_user("accountant@example.org", "ACNT")
        UserPermission.objects.create(user=accountant, permission="approve_bookings", allowed=False)
        RolePermission.objects.create(role="ACNT", permission="approve_accounts", allowed=True)
        self.assertFalse(has_personal_grant(accountant, "approve_bookings"))
        self.assertFalse(may_open_role_page(accountant, ["PTR"], "approve_accounts"))
        self.client.force_login(accountant)
        self.assertEqual(self.client.get(TRIP_APPROVALS_URL).status_code, NO_ACCESS)

    def test_reports_app_is_told_the_shared_permission(self):
        pastor = make_user("pastor3@example.org", "PTR")
        share_permission(pastor, "release_vouchers")
        self.client.force_login(pastor)
        viewer = self.client.get("/reports/api/records/").json()["viewer"]
        self.assertIn("release_vouchers", viewer["permissions"])


class ReportsAppSourceTests(SimpleTestCase):
    def source(self, relative_path):
        return (FRONTEND_SOURCE / relative_path).read_text(encoding="utf-8")

    def test_records_tabs_follow_the_persons_permissions(self):
        self.assertIn("recordsTabsFor(roleFromViewer(VIEWER), VIEWER?.permissions ?? [])", self.source("pages/Records.tsx"))

    def test_live_board_and_roster_use_today(self):
        self.assertIn("const today = todayOf(dataset);", self.source("pages/LiveBoard.tsx"))
        self.assertNotIn("trip.date === dataset.dmax", self.source("pages/LiveBoard.tsx"))
        self.assertIn("rosterDayChoices(", self.source("pages/Roster.tsx"))

    def test_trip_approvals_page_opens_for_a_shared_permission(self):
        self.assertIn("rolesOrAnyPermission: ['approve_bookings']", self.source("routes.ts"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_5.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
