"""Browser end-to-end tests: sign in as each role and open every page that role is given.

Runs against a throwaway test database. Needs the built reports app (see e2e/README.md):
    python manage.py test e2e
"""
import os
import traceback
import unittest
from datetime import time, timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.core.signals import got_request_exception
from django.test import override_settings
from django.utils import timezone

from cashier.models import Campus, Cashier, ServiceSchedule, Vehicle
from ops_reports.models import TeamsAlertSetting

try:
    from playwright.sync_api import expect, sync_playwright
except ImportError:  # Playwright is only needed for these tests
    sync_playwright = None

TEST_PASSWORD = "e2e-only-Passw0rd!"

COMMON_PAGES = {"overview", "alerts", "campuses", "leaders", "vehicles", "records", "definitions", "releases"}
REPORT_PAGES_BY_ROLE = {
    "pastor": COMMON_PAGES | {"approvals", "roster"},
    "cashier": COMMON_PAGES | {"reconcile", "payouts"},
    "accounting": COMMON_PAGES | {"reconcile", "payouts"},
    "operations": COMMON_PAGES | {"approvals", "reconcile", "roster", "liveboard", "issues", "payouts"},
    "admin": COMMON_PAGES | {"approvals", "reconcile", "roster", "liveboard", "issues", "payouts",
                             "fares", "audit", "health", "backups", "manage", "settings", "email"},
}
LANDING_PATH_BY_ROLE = {
    "leader": "/trip/",
    "pastor": "/reports/records/",
    "cashier": "/reports/records/",
    "accounting": "/reports/",
    "operations": "/reports/",
    "admin": "/reports/",
}
USER_TYPE_BY_ROLE = {"leader": "LE", "pastor": "PTR", "cashier": "FI", "accounting": "ACNT", "operations": "MGMT", "admin": "ADMIN"}
CLASSIC_PAGES_BY_ROLE = {
    "leader": ["/trip/", "/attendees/", "/vouchers/", "/history/"],
    "pastor": ["/approvals_list/", "/leaders/approvals_list/", "/approval-history/"],
    "cashier": ["/?classic=1"],
    "accounting": ["/accounting/"],
}


@unittest.skipIf(sync_playwright is None, "Playwright is not installed")
@override_settings(SECURE_SSL_REDIRECT=False, SESSION_COOKIE_SECURE=False, CSRF_COOKIE_SECURE=False,
                   ALLOWED_HOSTS=["localhost", "127.0.0.1"])
class RolePageTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls):
        built_page = Path(settings.BASE_DIR) / "templates" / "ops_reports" / "index.html"
        if not built_page.exists():
            raise RuntimeError("Build the reports app first: see e2e/README.md")
        # Playwright's sync API runs an event loop, which Django would otherwise refuse to query inside
        os.environ["DJANGO_ALLOW_ASYNC_UNSAFE"] = "true"
        super().setUpClass()
        cls.playwright = sync_playwright().start()
        cls.browser = cls.playwright.chromium.launch()

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.playwright.stop()
        super().tearDownClass()

    def setUp(self):
        self.campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.users = {role: self.create_user(role) for role in USER_TYPE_BY_ROLE}
        self.create_trips()
        # A live site already has this settings row. Creating it while other requests run can hit "database is locked" in SQLite
        TeamsAlertSetting.current()
        self.server_exceptions = []
        got_request_exception.connect(self.record_server_exception)
        self.addCleanup(got_request_exception.disconnect, self.record_server_exception)

    def create_user(self, role):
        return get_user_model().objects.create_user(
            email=f"{role}@example.test", password=TEST_PASSWORD, type=USER_TYPE_BY_ROLE[role], campus=self.campus,
            first_name=role.title(), last_name="Tester", is_active_leader=role == "leader", is_superuser=role == "admin")

    def create_trips(self):
        schedule = ServiceSchedule.objects.create(campus=self.campus, days="SUN", time=time(10, 0))
        vehicle = Vehicle.objects.create(name="Jeep", peso_price=1500)
        last_week = timezone.now() - timedelta(days=7)
        trip_details = {"leader": self.users["leader"], "campus": self.campus, "vehicle": vehicle,
                        "service_schedule": schedule, "date": last_week.date(), "time_arrived": last_week,
                        "plate_num": "ABC1234", "subsidy_amount": 1500, "capacity": 20}
        Cashier.objects.create(**trip_details)
        Cashier.objects.create(**trip_details, approved_by=self.users["pastor"], amount_released=750, completed=True)

    def record_server_exception(self, sender, request=None, **signal_arguments):
        """Keep the traceback of a server error, which the test server does not print by itself."""
        self.server_exceptions.append(f"{request.path if request else ''}\n{traceback.format_exc()}")

    def open_session(self, role):
        context = self.browser.new_context(base_url=self.live_server_url, viewport={"width": 1366, "height": 860})
        self.addCleanup(context.close)
        page = context.new_page()
        self.server_errors = []
        page.on("response", lambda response: response.status >= 500 and self.server_errors.append(response.url))
        page.goto("/login/")
        page.fill('input[name="username"]', self.users[role].email)
        page.fill('input[name="password"]', TEST_PASSWORD)
        page.click('button[type="submit"]')
        page.wait_for_url(f"**{LANDING_PATH_BY_ROLE[role]}")
        return page

    def check_report_pages(self, role):
        page = self.open_session(role)
        script_errors = []
        page.on("pageerror", lambda error: script_errors.append(str(error)))
        page.goto("/reports/records/")
        expect(page.locator("h1")).to_be_visible()
        # The sidebar appears only after the records have loaded, which can take longer than the heading
        page.wait_for_load_state("networkidle")
        expect(page.locator("nav.side .nav a").first).to_be_attached(timeout=30000)
        sidebar_links = page.locator("nav.side .nav a").evaluate_all("links => links.map(link => link.getAttribute('href'))")
        offered_pages = {link.split("?")[0].strip("/").split("/")[-1] for link in sidebar_links if link.startswith("/reports/")}
        offered_pages = {"overview" if name == "reports" else name for name in offered_pages}
        # A person with manage_issues reports issues from the Issues page, so the sidebar may omit that entry
        offered_pages.discard("reportissue")
        self.assertEqual(offered_pages, REPORT_PAGES_BY_ROLE[role], "\n".join(self.server_exceptions))

        for view in sorted(REPORT_PAGES_BY_ROLE[role]):
            with self.subTest(role=role, page=view):
                path = "/reports/?overview=1" if view == "overview" else f"/reports/{view}/"
                page.goto(path)
                expect(page.locator("h1").first).to_be_visible()
                if view != "overview":
                    # The app falls back to the overview when a page is not allowed
                    expect(page.locator("h1").first).not_to_have_text("Operations overview")
                page.wait_for_load_state("networkidle")
        self.assertEqual(script_errors, [])
        self.assertEqual(self.server_errors, [], "\n".join(self.server_exceptions))

    def check_classic_pages(self, role):
        page = self.open_session(role)
        for path in CLASSIC_PAGES_BY_ROLE[role]:
            with self.subTest(role=role, page=path):
                response = page.goto(path)
                self.assertEqual(response.status, 200)
                self.assertTrue(page.url.endswith(path), page.url)
        self.assertEqual(self.server_errors, [], "\n".join(self.server_exceptions))

    def test_leader_pages(self):
        self.check_classic_pages("leader")

    def test_pastor_pages(self):
        self.check_report_pages("pastor")
        self.check_classic_pages("pastor")

    def test_cashier_pages(self):
        self.check_report_pages("cashier")
        self.check_classic_pages("cashier")

    def test_accounting_pages(self):
        self.check_report_pages("accounting")
        self.check_classic_pages("accounting")

    def test_operations_pages(self):
        self.check_report_pages("operations")

    def test_admin_pages(self):
        self.check_report_pages("admin")

    def test_leader_is_kept_out_of_staff_pages(self):
        page = self.open_session("leader")
        for path in ["/reports/", "/accounting/", "/approvals_list/"]:
            with self.subTest(page=path):
                page.goto(path)
                self.assertTrue(page.url.rstrip("/").endswith("/trip"), page.url)

    def test_signed_out_visitor_is_sent_to_sign_in(self):
        context = self.browser.new_context(base_url=self.live_server_url)
        self.addCleanup(context.close)
        page = context.new_page()
        page.goto("/reports/")
        self.assertIn("/login/", page.url)
