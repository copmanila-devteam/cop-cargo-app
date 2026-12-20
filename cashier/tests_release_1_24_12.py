"""Release 1.24.12: logo in the invite QR code, no more spinners, date and time on every alert."""
import re
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from cashier.models import Campus, Cashier
from cashier.release_notes_data import RELEASES
from ops_reports.alert_feed import build_server_alerts, when_label
from ops_reports.models import Issue

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
WHEN_PATTERN = r": \d{2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2} (AM|PM)$"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


def read_source(*path_parts):
    return PROJECT_ROOT.joinpath(*path_parts).read_text(encoding="utf-8")


class AlertDateAndTimeTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_label_is_written_in_portal_time(self):
        moment = timezone.make_aware(datetime(2026, 12, 20, 9, 40))
        self.assertEqual(when_label("Latest booking", moment), "Latest booking: 20 Dec 2026, 09:40 AM")
        self.assertEqual(when_label("Latest booking", None), "")

    def test_every_portal_alert_carries_a_date_and_time(self):
        pastor = make_user("pastor@example.org", "PTR")
        approved_leader = make_user("leader@example.org", "LE", is_active_leader=True)
        make_user("newleader@example.org", "LE")  # waits for account approval
        today = timezone.localdate()
        Cashier.objects.create(leader=approved_leader, campus=pastor.campus, date=today,
                               time_arrived=timezone.make_aware(datetime(today.year, today.month, today.day, 9, 40)))
        Issue.objects.create(subject="Cannot print a voucher", raised_by=pastor)
        alerts = {alert["category"]: alert for alert in build_server_alerts(today)}
        self.assertEqual(set(alerts), {"trip_approvals", "account_approvals", "issues"})
        self.assertTrue(alerts["trip_approvals"]["when"].endswith(", 09:40 AM"))
        for category, expected_start in (("trip_approvals", "Latest booking"), ("account_approvals", "Latest sign-up"), ("issues", "Latest report")):
            self.assertTrue(alerts[category]["when"].startswith(expected_start), alerts[category]["when"])
            self.assertRegex(alerts[category]["when"], WHEN_PATTERN)

    def test_feed_sends_the_date_and_time_to_the_alerts_page(self):
        pastor = make_user("pastor2@example.org", "PTR")
        approved_leader = make_user("leader2@example.org", "LE", is_active_leader=True)
        Cashier.objects.create(leader=approved_leader, campus=pastor.campus, date=timezone.localdate(), time_arrived=timezone.now())
        self.client.force_login(pastor)
        feed = self.client.get("/reports/api/alerts/feed/").json()
        self.assertTrue(feed["alerts"])
        self.assertRegex(feed["alerts"][0]["when"], WHEN_PATTERN)

    def test_alerts_page_shows_the_date_and_time(self):
        page = read_source("ops_reports", "frontend", "src", "pages", "Alerts.tsx")
        self.assertIn('className="alert-when"', page)
        self.assertIn("momentLabel(new Date())", page)


class NoSpinnerTests(TestCase):
    def test_no_page_or_script_still_has_a_spinner(self):
        checked_files = [
            ("templates", "Pastor", "approvals.html"), ("templates", "Pastor", "account_approvals.html"), ("templates", "Pastor", "approval_history.html"),
            ("templates", "cargo_form.html"), ("ops_reports", "frontend", "src", "components", "Skeleton.tsx"), ("ops_reports", "frontend", "src", "styles.css"),
        ]
        for path_parts in checked_files:
            source = read_source(*path_parts)
            self.assertNotIn("spinner", source.lower(), "/".join(path_parts))

    def test_pastor_pages_show_the_logo_loader_while_they_load(self):
        self.client.force_login(make_user("pastor3@example.org", "PTR"))
        for url_name in ("approvals", "account-approvals", "reports-trip"):
            response = self.client.get(reverse(url_name))
            self.assertEqual(response.status_code, 200, url_name)
            self.assertContains(response, 'class="cargo-inline-loader"')
            self.assertContains(response, "Your data is on the way")
            self.assertContains(response, "css/cargo-loader.css")
            self.assertNotContains(response, "spinner-border")

    def test_inline_loader_respects_reduced_motion(self):
        styles = read_source("static", "css", "cargo-loader.css")
        self.assertIn(".cargo-inline-loader {", styles)
        self.assertIn("@media (prefers-reduced-motion: reduce) { .cargo-inline-loader { animation: none; } }", styles)


class InviteQrLogoTests(TestCase):
    def test_members_page_gives_the_logo_to_the_qr_code(self):
        self.client.force_login(make_user("leader3@example.org", "LE", is_active_leader=True))
        self.assertContains(self.client.get(reverse("manage-attendees")), 'data-attendees-logo-url-value="/static/img/cargo_logo.png"')

    def test_qr_code_keeps_enough_error_correction_for_the_logo(self):
        qr_script = read_source("static", "js", "invite-qr.js")
        self.assertIn("const ERROR_CORRECTION_LEVEL = 'H';", qr_script)
        self.assertIn("if (isImageReady(logoImage)) drawLogoInTheMiddle(", qr_script)
        share = float(re.search(r"const LOGO_WIDTH_SHARE = ([\d.]+);", qr_script).group(1))
        self.assertLessEqual(share, 0.4)

    def test_page_script_draws_both_codes_with_the_logo(self):
        page_script = read_source("static", "js", "attendees.js")
        self.assertEqual(page_script.count(", this._inviteQrLogo);"), 2)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_13.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
