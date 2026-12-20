"""Release 1.24.13: Report a problem button at the top of Leader pages, with an automatic screenshot."""
import base64
import json
import re
import tempfile
from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.issues_views import MAX_SCREENSHOT_BYTES
from ops_reports.models import Issue

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
REPORT_URL = "/reports/api/issues/report/"
PHONE_BROWSER = "Mozilla/5.0 (Linux; Android 14) Chrome/131.0 Mobile Safari/537.36"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


def picture_data_url(picture_format="JPEG", size=(320, 200)):
    buffer = BytesIO()
    Image.new("RGB", size, (10, 125, 90)).save(buffer, picture_format)
    return f"data:image/{picture_format.lower()};base64," + base64.b64encode(buffer.getvalue()).decode()


class ReportAProblemTestCase(TestCase):
    """Screenshots are written to a temporary folder, never to the real private folder."""

    def setUp(self):
        temporary_folder = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_folder.cleanup)
        self.screenshot_root = Path(temporary_folder.name)
        settings_override = override_settings(ISSUE_SCREENSHOT_ROOT=self.screenshot_root)
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True)
        self.client.force_login(self.leader)

    def send_report(self, **fields):
        report = {"category": "A page shows an error", "subject": "Cannot submit my trip", "message": "The Submit button does nothing.",
                  "page": "https://cop-cargo.com/attendees/", **fields}
        return self.client.post(REPORT_URL, json.dumps(report), content_type="application/json", HTTP_USER_AGENT=PHONE_BROWSER)


class ReportWithScreenshotTests(ReportAProblemTestCase):
    def test_report_keeps_the_page_the_browser_the_campus_and_the_screenshot(self):
        response = self.send_report(screenshot=picture_data_url())
        self.assertEqual(response.status_code, 201, response.content)
        issue = Issue.objects.get()
        self.assertEqual((issue.raised_by, issue.campus, issue.page_url, issue.browser), (self.leader, self.leader.campus, "https://cop-cargo.com/attendees/", PHONE_BROWSER))
        self.assertTrue(issue.screenshot.name.endswith(f"issue-{issue.id}.jpg"))
        saved_file = self.screenshot_root / issue.screenshot.name
        self.assertTrue(saved_file.is_file())
        first_message = issue.messages.get().body
        for expected in ("The Submit button does nothing.", "Page: https://cop-cargo.com/attendees/", "Reported by: leader@example.org", "Campus: ",
                         f"Browser: {PHONE_BROWSER}", "Signed in: yes, as ", "Last sign-in: ", "Screenshot: attached"):
            self.assertIn(expected, first_message)

    def test_report_without_a_screenshot_is_still_accepted(self):
        self.assertEqual(self.send_report().status_code, 201)
        issue = Issue.objects.get()
        self.assertFalse(issue.screenshot)
        self.assertIn("Screenshot: none", issue.messages.get().body)

    def test_png_is_accepted(self):
        self.assertEqual(self.send_report(screenshot=picture_data_url("PNG")).status_code, 201)
        self.assertTrue(Issue.objects.get().screenshot.name.endswith(".png"))

    def test_a_file_that_is_not_a_picture_is_refused_and_nothing_is_saved(self):
        not_a_picture = "data:image/jpeg;base64," + base64.b64encode(b"<script>alert(1)</script>").decode()
        for bad_screenshot in (not_a_picture, "data:image/jpeg;base64,@@@not-base64@@@", "https://example.org/picture.jpg", picture_data_url("GIF")):
            response = self.send_report(screenshot=bad_screenshot)
            self.assertEqual(response.status_code, 400, bad_screenshot[:40])
        self.assertEqual(Issue.objects.count(), 0)
        self.assertEqual(list(self.screenshot_root.rglob("*.*")), [])

    def test_a_screenshot_over_the_limit_is_refused(self):
        too_large = "data:image/jpeg;base64," + base64.b64encode(b"x" * (MAX_SCREENSHOT_BYTES + 1)).decode()
        response = self.send_report(screenshot=too_large)
        self.assertEqual(response.status_code, 400)
        self.assertIn("too large", response.json()["error"])

    def test_long_page_and_browser_are_cut_to_fit(self):
        response = self.client.post(REPORT_URL, json.dumps({"subject": "Long", "message": "Long", "page": "https://cop-cargo.com/" + "a" * 600}),
                                    content_type="application/json", HTTP_USER_AGENT="B" * 900)
        self.assertEqual(response.status_code, 201)
        issue = Issue.objects.get()
        self.assertEqual((len(issue.page_url), len(issue.browser)), (300, 400))

    def test_signed_out_person_cannot_send_through_this_address(self):
        self.client.logout()
        self.assertEqual(self.send_report().status_code, 302)
        self.assertEqual(Issue.objects.count(), 0)


class ScreenshotAccessTests(ReportAProblemTestCase):
    def setUp(self):
        super().setUp()
        self.send_report(screenshot=picture_data_url())
        self.issue = Issue.objects.get()
        self.screenshot_url = reverse("ops-reports-issue-screenshot", args=[self.issue.id])

    def test_sender_and_system_admin_can_open_it(self):
        response = self.client.get(self.screenshot_url)
        self.assertEqual((response.status_code, response["Content-Type"], response["X-Content-Type-Options"]), (200, "image/jpeg", "nosniff"))
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(b"".join(response.streaming_content)[:3], b"\xff\xd8\xff")
        system_admin = make_user("admin@example.org", "ADMIN", is_superuser=True, is_staff=True)
        self.client.force_login(system_admin)
        self.assertEqual(self.client.get(self.screenshot_url).status_code, 200)

    def test_another_leader_a_pastor_and_a_signed_out_person_cannot(self):
        for email, user_type, extra_fields in (("other@example.org", "LE", {"is_active_leader": True}), ("pastor@example.org", "PTR", {})):
            self.client.force_login(make_user(email, user_type, **extra_fields))
            self.assertEqual(self.client.get(self.screenshot_url).status_code, 403, email)
        self.client.logout()
        self.assertEqual(self.client.get(self.screenshot_url).status_code, 302)

    def test_issue_without_a_screenshot_answers_not_found(self):
        self.send_report()
        plain_issue = Issue.objects.exclude(pk=self.issue.pk).get()
        self.assertEqual(self.client.get(reverse("ops-reports-issue-screenshot", args=[plain_issue.id])).status_code, 404)

    def test_screenshot_is_outside_the_media_and_static_folders(self):
        private_root = Path(settings.BASE_DIR) / "private" / "issue_screenshots"
        with override_settings(ISSUE_SCREENSHOT_ROOT=private_root):
            self.assertEqual(Path(Issue._meta.get_field("screenshot").storage.location), private_root.resolve())
        for public_folder in (Path(settings.MEDIA_ROOT), Path(settings.BASE_DIR) / "static"):
            self.assertNotIn(public_folder.resolve(), private_root.resolve().parents)
        self.assertIn("/private/", (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_issues_page_gets_the_report_details(self):
        self.client.force_login(make_user("admin2@example.org", "ADMIN", is_superuser=True, is_staff=True))
        issue = self.client.get(f"/reports/api/issues/{self.issue.id}/").json()["issue"]
        self.assertEqual((issue["page_url"], issue["browser"], issue["has_screenshot"]), ("https://cop-cargo.com/attendees/", PHONE_BROWSER, True))


class ReportButtonOnLeaderPagesTests(TestCase):
    def test_every_leader_page_has_the_button_at_the_top(self):
        self.client.force_login(make_user("leader2@example.org", "LE", is_active_leader=True))
        for url_name in ("cashier_entry", "manage-attendees", "vouchers-list", "booking-history"):
            page = self.client.get(reverse(url_name)).content.decode()
            self.assertIn('id="report-problem-open"', page, url_name)
            self.assertIn('id="report-problem-dialog"', page, url_name)
            self.assertIn("js/report-problem.js", page, url_name)
            self.assertIn('data-screenshot-library="/static/js/vendor/html2canvas.min.js"', page, url_name)
            # 1.24.16: the top bar with the collapsing menu became a side menu; the button sits in the slim bar at the top.
            top_bar = page[page.index('<header class="leader-topbar">'):page.index("</header>")]
            self.assertIn('id="report-problem-open"', top_bar, url_name)

    def test_screenshot_library_is_fetched_only_when_the_button_is_pressed(self):
        self.client.force_login(make_user("leader3@example.org", "LE", is_active_leader=True))
        page = self.client.get(reverse("manage-attendees")).content.decode()
        self.assertNotIn('<script src="/static/js/vendor/html2canvas.min.js"', page)
        report_script = (PROJECT_ROOT / "static" / "js" / "report-problem.js").read_text(encoding="utf-8")
        self.assertIn("if (window.html2canvas) return Promise.resolve();", report_script)

    def test_library_keeps_its_licence_notice(self):
        library = (PROJECT_ROOT / "static" / "js" / "vendor" / "html2canvas.min.js").read_text(encoding="utf-8")
        self.assertIn("html2canvas 1.4.1", library[:200])
        self.assertIn("Released under MIT License", library[:300])


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_14.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
