"""Release 1.24.23: a "Need help signing in?" guide on the sign-in page."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"


class SignInHelpTests(TestCase):
    def setUp(self):
        self.page = self.client.get(reverse("login-cargo")).content.decode()
        self.guide = self.page[self.page.index('<dialog class="login-help-dialog"'):self.page.index("</dialog>", self.page.index('<dialog class="login-help-dialog"'))]

    def test_link_is_on_the_sign_in_page_outside_the_sign_in_form(self):
        self.assertIn("Need help signing in?", self.page)
        self.assertGreater(self.page.index('id="login-help-open"'), self.page.index("</form>"))
        self.assertIn('fw-semibold login-help-open" id="login-help-open"', self.page)  # standard button classes since 1.24.40

    def test_guide_asks_one_question_with_four_choices(self):
        choices = re.findall(r'data-login-help-go="([a-z]+)">([^<]+)<', self.guide)
        # 1.24.62 adds "howto" first: the general user guide steps with pictures.
        # 1.24.102 adds "questions": the common sign-in questions.
        self.assertEqual([name for name, _text in choices], ["howto", "questions", "password", "leader", "staff", "new"])
        for name, _text in choices:
            self.assertIn(f'data-login-help-step="{name}" hidden', self.guide)
        self.assertIn('data-login-help-step="start"', self.guide)

    def test_each_choice_ends_in_the_right_next_step(self):
        step = lambda name: self.guide[self.guide.index(f'data-login-help-step="{name}"'):].split("data-login-help-step=", 2)[1]
        self.assertIn(f'href="{reverse("password_reset")}">Reset my password</a>', step("password"))
        self.assertIn("data-login-help-report>Report an issue</button>", step("leader"))  # renamed in 1.24.33
        self.assertIn("approved by your Pastor", step("leader"))
        self.assertIn(f'href="{settings.IT_REQUEST_FORM_URL}" target="_blank" rel="noopener noreferrer">Raise a Ticket to IT</a>', step("staff"))
        # Changed in 1.24.30: staff get the ticket only.
        self.assertNotIn("data-login-help-report", step("staff"))
        self.assertIn(f'href="{reverse("register")}">Create Account</a>', step("new"))
        self.assertIn("Ask your Leader for their invite link", step("new"))

    def test_report_a_problem_in_the_guide_opens_the_report_dialog(self):
        self.assertIn("document.getElementById('report-problem-open')", self.page)
        self.assertIn('id="report-problem-open"', self.page)

    def test_guide_is_only_on_the_sign_in_page(self):
        self.assertNotIn("login-help-dialog", self.client.get(reverse("release-notes")).content.decode())


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_24.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
