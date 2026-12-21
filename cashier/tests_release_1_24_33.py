"""Release 1.24.33: Report an issue wording for Leaders, Sign in again on the 403 page, unused files removed."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
PASSWORD = "correct-horse-battery"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password=PASSWORD, type=user_type, campus=campus, **extra_fields)


class ReportAnIssueWordingTests(TestCase):
    def test_leader_pages_say_report_an_issue_only(self):
        self.client.force_login(make_user("leader@example.org", "LE", is_active_leader=True))
        page = self.client.get(reverse("manage-attendees")).content.decode()
        self.assertIn('<span class="report-problem-label">Report an issue</span>', page)
        self.assertIn('id="report-problem-title">Report an issue</h2>', page)
        self.assertNotIn("Report a problem", page)

    def test_sign_in_page_says_report_an_issue(self):
        page = self.client.get(reverse("login-cargo")).content.decode()
        self.assertNotIn(">Report a problem<", page)
        self.assertIn("data-login-help-report>Report an issue</button>", page)
        script = (PROJECT_ROOT / "static" / "js" / "report-problem.js").read_text(encoding="utf-8")
        self.assertIn("openButtonLabel.textContent = 'Report an issue';", script)


class SignInAgainTests(TestCase):
    def test_signed_in_person_gets_a_sign_out_form_that_returns_to_the_page(self):
        self.client.force_login(make_user("leader2@example.org", "LE", is_active_leader=True))
        response = self.client.get("/approvals_list/")
        self.assertEqual(response.status_code, 403)
        page = response.content.decode()
        self.assertIn(f'action="{reverse("logout-cargo")}" method="post"', page)
        self.assertIn(f'name="next" value="{reverse("login-cargo")}?next=/approvals_list/"', page)
        self.assertIn(">Sign in again</button>", page)
        self.assertIn("csrfmiddlewaretoken", page)

    def test_signing_out_from_the_403_page_lands_on_sign_in_with_the_page_kept(self):
        self.client.force_login(make_user("leader3@example.org", "LE", is_active_leader=True))
        response = self.client.post(reverse("logout-cargo"), {"next": f'{reverse("login-cargo")}?next=/approvals_list/'})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], f'{reverse("login-cargo")}?next=/approvals_list/')
        self.assertNotIn("_auth_user_id", self.client.session)


class UnusedFilesTests(SimpleTestCase):
    def test_shadowed_copies_under_cashier_static_are_gone(self):
        # These were shadowed by the same paths under static/ (STATICFILES_DIRS is searched first), so they were never served.
        for relative_path in ("css/cargo_form.css", "css/mobile_data_views.css", "css/toast.css", "img/cargo_logo.png",
                              "js/attendees.js", "js/history.js", "js/register.js", "js/stimulus.js", "js/vouchers.js"):
            self.assertFalse((PROJECT_ROOT / "cashier" / "static" / relative_path).exists(), relative_path)
            self.assertTrue((PROJECT_ROOT / "static" / relative_path).exists(), relative_path)

    def test_member_pages_css_has_no_menu_bar_rules(self):
        css = (PROJECT_ROOT / "static" / "css" / "cargo_form.css").read_text(encoding="utf-8")
        self.assertNotIn("navbar", css)
        self.assertIn(".photo-list-item {", css)


class TripPageDropdownTests(SimpleTestCase):
    def test_every_trip_dropdown_has_the_same_arrow(self):
        from cashier.forms import CashierEntryForm
        for field_name in ("start_location", "campus", "service_schedule", "subsidy_type", "vehicle"):
            self.assertEqual(CashierEntryForm.base_fields[field_name].widget.attrs["class"], "form-select", field_name)

    def test_unchosen_dropdowns_show_their_hint_in_grey(self):
        css = (PROJECT_ROOT / "static" / "css" / "cargo_form.css").read_text(encoding="utf-8")
        self.assertIn('.form-select:has(option[value=""]:checked) { color: #94a3b8 !important; }', css)


class LeaderWordingAndPlacementTests(SimpleTestCase):
    def test_members_heading_and_count_wording(self):
        trip_page = (PROJECT_ROOT / "templates" / "cargo_form.html").read_text(encoding="utf-8")
        self.assertIn("Select Members Who Will Join<span class=\"required-mark\"", trip_page)  # shortened in 1.24.34
        self.assertIn("of ${tickBoxes.length} selected`", trip_page)
        self.assertNotIn("Tick who is riding", trip_page)

    def test_report_an_issue_is_pushed_to_the_right(self):
        self.assertIn(".leader-topbar-title { margin-right: auto;", (PROJECT_ROOT / "static" / "css" / "leader-sidebar.css").read_text(encoding="utf-8"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_34.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
