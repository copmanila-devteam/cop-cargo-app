"""Release 1.24.18: Report a problem from the sign-in page without signing in, and on Pastor, Cashier and Accounting pages."""
import base64
import json
import re
import tempfile
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.issues_views import ANONYMOUS_CONTACT_NEEDED, ANONYMOUS_REPORTS_PER_HOUR
from ops_reports.models import Issue, LoginAttempt

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
ANONYMOUS_URL = "/reports/api/issues/report-anonymous/"
BROWSER = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/604.1"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


def picture_data_url():
    buffer = BytesIO()
    Image.new("RGB", (200, 120), (10, 125, 90)).save(buffer, "JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()


class AnonymousReportTestCase(TestCase):
    def setUp(self):
        cache.clear()
        temporary_folder = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_folder.cleanup)
        settings_override = override_settings(ISSUE_SCREENSHOT_ROOT=Path(temporary_folder.name))
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        self.leader = make_user("leader@example.org", "LE", first_name="Ana", last_name="Cruz", go_group_id=4321)

    def send(self, **fields):
        report = {"category": "Cannot sign in", "subject": "My password is refused", "message": "It says invalid login.", "page": "https://cop-cargo.com/login/", **fields}
        return self.client.post(ANONYMOUS_URL, json.dumps(report), content_type="application/json", HTTP_USER_AGENT=BROWSER, REMOTE_ADDR="203.0.113.9")


class ReportWithoutSigningInTests(AnonymousReportTestCase):
    def test_categories_are_given_without_signing_in(self):
        response = self.client.get(ANONYMOUS_URL)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Cannot sign in", response.json()["categories"])

    def test_report_with_an_email_reaches_the_issues_page_with_account_and_sign_in_details(self):
        LoginAttempt.objects.create(email="leader@example.org", ip="203.0.113.9", success=False)
        LoginAttempt.objects.create(email="LEADER@example.org", ip="203.0.113.9", success=False)
        LoginAttempt.objects.create(email="someone@else.org", ip="198.51.100.4", success=False)
        response = self.send(email="Leader@Example.org", screenshot=picture_data_url())
        self.assertEqual((response.status_code, response.json()), (201, {"ok": True}))
        issue = Issue.objects.get()
        self.assertEqual((issue.raised_by, issue.campus, issue.browser, issue.page_url), (None, self.leader.campus, BROWSER, "https://cop-cargo.com/login/"))
        self.assertTrue(issue.subject.startswith("[Sign-in page] [Cannot sign in] My password is refused"))
        self.assertTrue(issue.screenshot)
        body = issue.messages.get().body
        for expected in ("It says invalid login.", "Reported by: someone who was not signed in", "Says they are: email Leader@Example.org",
                         "Account match: leader@example.org (Leader", "leader not approved yet", f"Browser: {BROWSER}", "Address: 203.0.113.9", "Signed in: no",
                         "Sign-ins with this email in the last 24 hours: 2 failed, 0 successful", "Failed sign-ins from this address in the last 24 hours: 2", "Screenshot: attached"):
            self.assertIn(expected, body)

    def test_cop_id_or_name_is_enough(self):
        self.assertEqual(self.send(cop_id="4321").status_code, 201)
        self.assertEqual(self.send(first_name="ana", last_name="CRUZ").status_code, 201)
        by_id, by_name = [issue.messages.get().body for issue in Issue.objects.order_by("id")]
        self.assertIn("Says they are: COP ID or Go Group ID 4321", by_id)
        self.assertIn("Account match: leader@example.org", by_id)
        self.assertIn("Says they are: name ana CRUZ", by_name)
        self.assertIn("Account match: leader@example.org", by_name)

    def test_someone_must_say_who_they_are(self):
        for fields in ({}, {"first_name": "Ana"}, {"last_name": "Cruz"}, {"email": "   "}):
            response = self.send(**fields)
            self.assertEqual((response.status_code, response.json()["error"]), (400, ANONYMOUS_CONTACT_NEEDED), fields)
        self.assertEqual(Issue.objects.count(), 0)

    def test_answer_is_the_same_whether_or_not_an_account_exists(self):
        known = self.send(email="leader@example.org")
        unknown = self.send(email="nobody@example.org")
        self.assertEqual((known.status_code, known.content), (unknown.status_code, unknown.content))
        self.assertIn("Account match: none", Issue.objects.order_by("-id").first().messages.get().body)

    def test_one_address_can_send_only_a_few_reports_an_hour(self):
        for _report in range(ANONYMOUS_REPORTS_PER_HOUR):
            self.assertEqual(self.send(email="leader@example.org").status_code, 201)
        self.assertEqual(self.send(email="leader@example.org").status_code, 429)
        self.assertEqual(Issue.objects.count(), ANONYMOUS_REPORTS_PER_HOUR)

    def test_a_script_that_fills_the_trap_field_gets_ok_and_nothing_is_kept(self):
        response = self.send(email="leader@example.org", website="https://spam.example")
        self.assertEqual((response.status_code, Issue.objects.count()), (201, 0))

    def test_title_and_description_are_still_required_and_a_bad_picture_refused(self):
        self.assertEqual(self.send(email="a@b.org", subject="").status_code, 400)
        self.assertEqual(self.send(email="a@b.org", message="").status_code, 400)
        self.assertEqual(self.send(email="a@b.org", screenshot="data:image/jpeg;base64," + base64.b64encode(b"not a picture").decode()).status_code, 400)
        self.assertEqual(Issue.objects.count(), 0)

    def test_post_without_the_csrf_token_is_refused(self):
        strict_client = Client(enforce_csrf_checks=True)
        response = strict_client.post(ANONYMOUS_URL, json.dumps({"subject": "x", "message": "y", "email": "a@b.org"}), content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Issue.objects.count(), 0)

    def test_signed_in_address_still_needs_a_sign_in(self):
        response = self.client.post("/reports/api/issues/report/", json.dumps({"subject": "x", "message": "y"}), content_type="application/json")
        self.assertEqual(response.status_code, 302)


class ReportButtonPlacementTests(TestCase):
    def test_sign_in_page_has_the_button_outside_the_sign_in_form(self):
        page = self.client.get(reverse("login-cargo")).content.decode()
        sign_in_form_end = page.index("</form>")
        self.assertGreater(page.index('id="report-problem-open"'), sign_in_form_end)
        for expected in ('id="report-problem-email"', 'id="report-problem-cop-id"', 'id="report-problem-first-name"', 'id="report-problem-last-name"', 'id="report-problem-website"',
                         'data-report-url="/reports/api/issues/report-anonymous/"', "report-problem-open--labelled", "csrfmiddlewaretoken"):
            self.assertIn(expected, page)

    def test_pastor_and_cashier_pages_raise_a_ticket_instead(self):
        # Changed in 1.24.30: one way to ask for help per person. Only Leaders report inside CarGO; everyone else raises a ticket to IT.
        for index, (user_type, url) in enumerate((("PTR", "/approvals_list/"), ("PTR", "/leaders/approvals_list/"), ("PTR", "/approval-history/"), ("FI", "/?classic=1"))):
            self.client.force_login(make_user(f"person{index}@example.org", user_type))
            page = self.client.get(url).content.decode()
            self.assertEqual(page.count('id="report-problem-open"'), 0, url)
            self.assertIn(">Raise a Ticket to IT</a>", page, url)

    def test_accounting_page_template_gets_it_through_the_shared_buttons(self):
        self.assertIn("partials/page_actions.html", (PROJECT_ROOT / "templates" / "Accountant" / "index.html").read_text(encoding="utf-8"))
        self.assertIn("partials/report_problem.html' with labelled=True", (PROJECT_ROOT / "templates" / "partials" / "page_actions.html").read_text(encoding="utf-8"))

    def test_leader_pages_still_have_exactly_one_button(self):
        self.client.force_login(make_user("leader9@example.org", "LE", is_active_leader=True))
        page = self.client.get(reverse("manage-attendees")).content.decode()
        self.assertEqual(page.count('id="report-problem-open"'), 1)
        self.assertNotIn('id="report-problem-email"', page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_19.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
