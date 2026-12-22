"""Release 1.24.40: simpler sign-in page."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.release_notes_data import RELEASES


class SimplerSignInPageTests(TestCase):
    def setUp(self):
        self.page = self.client.get(reverse("login-cargo")).content.decode()
        self.sign_in_form = self.page[self.page.index('<form action="#" method="POST">'):self.page.index("</form>")]

    def test_login_and_create_account_are_side_by_side_in_the_form(self):
        actions = self.sign_in_form[self.sign_in_form.index('class="sign-in-actions"'):]
        self.assertLess(actions.index(">Sign in</button>"), actions.index(">Create account</a>"))
        self.assertIn(f'href="{reverse("register")}" class="btn btn-outline-success', actions)
        self.assertNotIn("Don't have an account?", self.page)

    def test_forgot_password_is_under_the_password_box_and_in_the_help_guide(self):
        # 1.24.101: also shown directly on the form.
        self.assertIn("Forgot password?", self.sign_in_form)
        self.assertEqual(self.page.count(f'href="{reverse("password_reset")}"'), 2)
        self.assertIn(f'href="{reverse("password_reset")}">Reset my password</a>', self.page)

    def test_report_an_issue_opens_from_the_help_guide_only(self):
        self.assertRegex(self.page, r'id="report-problem-open"[^>]* hidden>')
        self.assertIn("data-login-help-report>Something else is wrong (Report an issue)</button>", self.page)

    def test_buttons_below_the_form_are_ordered_and_share_one_style(self):
        more = self.page[self.page.index('class="sign-in-more"'):]
        self.assertLess(more.index('id="install-app-button"'), more.index('id="login-help-open"'))
        for button_id in ("install-app-button", "login-help-open"):
            self.assertRegex(self.page, rf'class="btn [^"]*w-100 py-2 fw-semibold [^"]*" id="{button_id}"')

    def test_signed_in_pages_still_show_the_report_button(self):
        self.assertNotIn("opener_hidden", (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_41.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
