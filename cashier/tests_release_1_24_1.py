"""Release 1.24.1: optional labels, COP ID rule, no-access page, sign-in banner, maintenance window and in-app issue reports for Leaders."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.forms import InviteClaimForm, PassengerForm
from cashier.models import Campus
from cashier.release_notes_data import RELEASES, latest_release
from ops_reports.maintenance import MAINTENANCE_WINDOW_HOURS, forget_cached_state
from ops_reports.models import MaintenanceSetting

PROJECT_ROOT = Path(settings.BASE_DIR)
NO_ACCESS_HEADING = "You do not have access to this page"
SHORT_COP_ID = 123


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


class NoAccessPageTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_leader_opening_a_pastor_page_sees_the_no_access_page(self):
        self.client.force_login(make_user("leader@example.org", "LE", is_active_leader=True))
        response = self.client.get(reverse("approvals"))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, NO_ACCESS_HEADING, status_code=403)
        self.assertContains(response, 'href="/trip"', status_code=403)

    def test_pastor_opening_the_leader_trip_page_sees_the_no_access_page(self):
        self.client.force_login(make_user("pastor@example.org", "PTR"))
        response = self.client.get(reverse("cashier_entry"))
        self.assertContains(response, NO_ACCESS_HEADING, status_code=403)
        self.assertContains(response, 'href="/reports/records/"', status_code=403)

    def test_leader_opening_the_reports_app_sees_the_no_access_page(self):
        self.client.force_login(make_user("leader2@example.org", "LE", is_active_leader=True))
        self.assertContains(self.client.get("/reports/"), NO_ACCESS_HEADING, status_code=403)

    def test_portal_address_still_sends_each_role_to_its_own_home_page(self):
        self.client.force_login(make_user("leader3@example.org", "LE", is_active_leader=True))
        response = self.client.get("/")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "/trip")

    def test_each_role_still_opens_its_own_pages(self):
        self.client.force_login(make_user("pastor2@example.org", "PTR"))
        self.assertEqual(self.client.get(reverse("approvals")).status_code, 200)
        self.assertEqual(self.client.get("/reports/records/").status_code, 200)
        self.client.force_login(make_user("leader4@example.org", "LE", is_active_leader=True))
        self.assertEqual(self.client.get(reverse("cashier_entry")).status_code, 200)

    def test_signed_out_people_are_still_sent_to_sign_in(self):
        response = self.client.get("/reports/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])


class ReportIssueLinkTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_leader_reports_a_problem_inside_cargo(self):
        self.client.force_login(make_user("leader@example.org", "LE", is_active_leader=True))
        self.assertContains(self.client.get(reverse("report-issue")), "Report an issue")
        trip_page = self.client.get(reverse("cashier_entry")).content.decode()
        self.assertIn('href="/report-issue/"', trip_page)
        self.assertNotIn(settings.IT_REQUEST_FORM_URL, trip_page)

    def test_other_roles_still_go_to_the_it_request_form(self):
        self.client.force_login(make_user("cashier@example.org", "FI"))
        self.assertEqual(self.client.get(reverse("report-issue"))["Location"], settings.IT_REQUEST_FORM_URL)
        classic_page = self.client.get("/?classic=1").content.decode()
        self.assertIn(settings.IT_REQUEST_FORM_URL, classic_page)

    def test_link_falls_back_to_the_it_form_when_rendered_without_a_request(self):
        banner = render_to_string("partials/support_error_banner.html", {"it_request_form_url": "https://example.org/it"})
        self.assertIn('href="https://example.org/it" target="_blank"', banner)


class SignInPagesTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_sign_in_page_shows_the_newest_release(self):
        response = self.client.get(reverse("login-cargo"))
        self.assertContains(response, f"New in {settings.APP_VERSION}")
        self.assertContains(response, latest_release()["title"])
        self.assertContains(response, f'href="{reverse("release-notes")}"')

    def test_release_notes_page_opens_without_signing_in(self):
        self.assertEqual(self.client.get(reverse("release-notes")).status_code, 200)

    def test_password_reset_page_explains_when_a_link_is_sent(self):
        self.assertContains(self.client.get(reverse("password_reset")), "only if this email is registered")


class OptionalFieldTests(SimpleTestCase):
    def test_cop_id_shorter_than_six_digits_is_accepted(self):
        for form_class in (PassengerForm, InviteClaimForm):
            with self.subTest(form=form_class.__name__):
                cop_id_field = form_class.base_fields["cop_id"]
                self.assertFalse(cop_id_field.required)
                self.assertEqual(cop_id_field.clean(SHORT_COP_ID), SHORT_COP_ID)
                self.assertNotIn("6-digit", cop_id_field.widget.attrs["placeholder"])

    def test_trip_form_no_longer_asks_for_exactly_six_digits(self):
        trip_form_source = (PROJECT_ROOT / "templates" / "cargo_form.html").read_text(encoding="utf-8")
        self.assertNotIn("exactly 6 digits", trip_form_source)
        self.assertNotIn('min="100000"', trip_form_source)

    def test_invite_page_greets_without_kapatid_and_marks_optional_fields(self):
        invite_source = (PROJECT_ROOT / "templates" / "invite" / "invite_form.html").read_text(encoding="utf-8")
        self.assertNotIn("kapatid", invite_source.lower())
        self.assertIn("(Optional)", invite_source)

    def test_registration_marks_go_group_id_as_optional(self):
        from Account.forms import RegistrationForm
        self.assertEqual(RegistrationForm.base_fields["go_group_id"].label, "Go Group ID (Optional)")


class MaintenancePageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(forget_cached_state)

    def test_maintenance_page_shows_the_window_and_a_default_return_time(self):
        MaintenanceSetting.objects.create(is_enabled=True)
        forget_cached_state()
        response = self.client.get(reverse("login-cargo"))
        self.assertContains(response, f"Maintenance window: {MAINTENANCE_WINDOW_HOURS} hours", status_code=503)
        self.assertRegex(response.content.decode(), r"Back around \d{1,2}:\d{2} [AP]M")
        self.assertContains(response, "btn-success", status_code=503)

    def test_return_time_typed_by_the_system_admin_wins(self):
        MaintenanceSetting.objects.create(is_enabled=True, expected_back="around 9:15 PM")
        forget_cached_state()
        self.assertContains(self.client.get(reverse("login-cargo")), "Back around 9:15 PM", status_code=503)


class LoaderCaptionTests(SimpleTestCase):
    CAPTION = "Your data is on the way"

    def test_caption_is_on_the_loader_of_every_page_and_of_the_reports_app(self):
        self.assertIn(self.CAPTION, render_to_string("partials/cargo_loader.html"))
        reports_page_source = (PROJECT_ROOT / "ops_reports" / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn(self.CAPTION, reports_page_source)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_2.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))

    def test_trip_approvals_replaced_pending_approvals_in_the_reports_app(self):
        routes_source = (PROJECT_ROOT / "ops_reports" / "frontend" / "src" / "routes.ts").read_text(encoding="utf-8")
        self.assertIn("title: 'Trip Approvals'", routes_source)
        self.assertNotIn("title: 'Pending approvals'", routes_source)
