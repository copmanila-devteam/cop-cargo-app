"""Release 1.22: weekly report email sent through Brevo with the Ops Brief PNG attached."""
import base64
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from Account.brevo_email import build_brevo_payload, format_attachment_list
from cashier.models import Campus
from django.core.mail import EmailMultiAlternatives

SEND_URL = "/reports/api/report-email/send/"
TINY_PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 16).decode()


def make_user(email, type_):
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=type_, campus_id=1)


def valid_payload(**changes):
    payload = {
        "subject": "CarGo Operational Performance Report – December 7 – 13, 2026",
        "html_body": "<p>Good day,</p>", "text_body": "Good day,",
        "to": ["boss@cathedralofpraise.com.ph"], "cc": ["peer@cathedralofpraise.com.ph"],
        "ops_brief_png": TINY_PNG, "ops_brief_name": "CarGo Ops Brief - Week 50.png",
    }
    payload.update(changes)
    return payload


@override_settings(BREVO_API_KEY="test-key")
class SendReportEmailTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def post(self, payload):
        return self.client.post(SEND_URL, data=json.dumps(payload), content_type="application/json")

    def test_admin_sends_with_the_png_attached(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        with mock.patch("ops_reports.report_email_views.send_notification_email", return_value=True) as send:
            response = self.post(valid_payload())
        self.assertEqual(response.status_code, 200, response.content)
        arguments = send.call_args
        self.assertEqual(arguments.args[2], ["boss@cathedralofpraise.com.ph"])
        self.assertEqual(arguments.kwargs["cc_emails"], ["peer@cathedralofpraise.com.ph"])
        file_name, file_bytes, mimetype = arguments.kwargs["attachments"][0]
        self.assertEqual((file_name, mimetype), ("CarGo Ops Brief - Week 50.png", "image/png"))
        self.assertTrue(file_bytes.startswith(b"\x89PNG"))

    def test_people_without_the_permission_are_refused(self):
        self.client.force_login(make_user("mgmt@x.org", "MGMT"))
        self.assertEqual(self.post(valid_payload()).status_code, 403)

    def test_names_instead_of_addresses_are_refused(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        response = self.post(valid_payload(to="Leonardo Lagazon; RJ Jaurigue"))
        self.assertEqual(response.status_code, 400)
        self.assertIn("is not an email address", response.json()["error"])

    def test_a_non_png_attachment_is_refused(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        response = self.post(valid_payload(ops_brief_png=base64.b64encode(b"GIF89a").decode()))
        self.assertEqual(response.status_code, 400)

    def test_brevo_failure_is_reported(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        with mock.patch("ops_reports.report_email_views.send_notification_email", return_value=False):
            self.assertEqual(self.post(valid_payload()).status_code, 502)

    @override_settings(BREVO_API_KEY="")
    def test_missing_brevo_key_is_explained(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        self.assertEqual(self.post(valid_payload()).status_code, 503)


class BrevoAttachmentPayloadTests(TestCase):
    def test_attachments_become_base64_entries(self):
        message = EmailMultiAlternatives("Subject", "Body", "CarGO <no-reply@cop-cargo.com>", ["a@b.org"])
        message.attach("brief.png", b"\x89PNG-data", "image/png")
        payload = build_brevo_payload(message)
        self.assertEqual(payload["attachment"], [{"name": "brief.png", "content": base64.b64encode(b"\x89PNG-data").decode()}])

    def test_no_attachments_leave_the_payload_unchanged(self):
        message = EmailMultiAlternatives("Subject", "Body", "CarGO <no-reply@cop-cargo.com>", ["a@b.org"])
        self.assertNotIn("attachment", build_brevo_payload(message))
        self.assertEqual(format_attachment_list([]), [])


class LoginNextTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def test_signed_in_person_goes_to_the_reports_page_from_the_button(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        response = self.client.get("/login/?next=/reports/records/%3Fperiod%3Dw2026-12-07")
        self.assertEqual(response["Location"], "/reports/records/?period=w2026-12-07")

    def test_other_sites_and_non_report_pages_are_ignored(self):
        self.client.force_login(make_user("admin2@x.org", "ADMIN"))
        for unsafe_next in ("https://evil.example/reports/", "//evil.example/reports/", "/admin/"):
            with self.subTest(unsafe_next):
                self.assertNotIn("evil", self.client.get(f"/login/?next={unsafe_next}")["Location"])
                self.assertFalse(self.client.get(f"/login/?next={unsafe_next}")["Location"].startswith("/admin"))

    def test_signed_out_person_sees_the_login_page(self):
        self.assertEqual(self.client.get("/login/?next=/reports/approvals/").status_code, 200)


class AlertEmailButtonTests(TestCase):
    def test_alert_email_has_buttons_and_no_raw_links(self):
        from .alert_feed import email_html, email_text
        alert = {"title": "2 bookings waiting for approval at Main", "detail": "The oldest has waited 2 days.", "link": "/reports/approvals/", "campus": "Main"}
        html = email_html("Emmanuel", [alert], "https://cop-cargo.com")
        self.assertIn('href="https://cop-cargo.com/login/?next=/reports/approvals/%3Fperiod%3Dall%26fcampus%3DMain"', html)
        self.assertIn(">Open in CarGO</a>", html)
        self.assertNotIn("https://", email_text("Emmanuel", [alert], "https://cop-cargo.com"))


@override_settings(BREVO_API_KEY="test-key")
class SummaryImageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def setUp(self):
        import tempfile
        self.media_folder = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.media_folder)
        self.override.enable()

    def tearDown(self):
        self.override.disable()

    def test_summary_is_hosted_and_linked_in_the_body(self):
        self.client.force_login(make_user("admin@x.org", "ADMIN"))
        payload = valid_payload(html_body='<p><img src="__CARGO_SUMMARY_IMAGE__"></p>', summary_png=TINY_PNG)
        with mock.patch("ops_reports.report_email_views.send_notification_email", return_value=True) as send:
            self.client.post(SEND_URL, data=json.dumps(payload), content_type="application/json")
        sent_html = send.call_args.kwargs["html_body"]
        self.assertNotIn("__CARGO_SUMMARY_IMAGE__", sent_html)
        image_path = sent_html.split('src="http://testserver')[1].split('"')[0]
        self.client.logout()
        image_response = self.client.get(image_path)  # mail apps load it without signing in
        self.assertEqual((image_response.status_code, image_response["Content-Type"]), (200, "image/png"))

    def test_unknown_or_malformed_tokens_are_not_found(self):
        self.assertEqual(self.client.get("/reports/brief/" + "a" * 43 + ".png").status_code, 404)
        self.assertEqual(self.client.get("/reports/brief/..%2F..%2Fdb.png").status_code, 404)


class EmailBodyCleaningTests(TestCase):
    def test_scripts_handlers_and_script_links_are_removed(self):
        from .report_email_views import remove_active_content
        dirty = '<p onclick="steal()">Hi</p><script>alert(1)</script><a href="javascript:alert(2)">x</a><img src=x onerror=alert(3)><iframe src="//evil"></iframe>'
        cleaned = remove_active_content(dirty)
        for dangerous in ("<script", "onclick", "onerror", "javascript:", "<iframe"):
            self.assertNotIn(dangerous, cleaned.lower())
        self.assertIn("<p>Hi</p>", cleaned)

    def test_report_buttons_and_pictures_survive(self):
        from .report_email_views import remove_active_content
        safe = '<a href="https://cop-cargo.com/login/?next=/reports/" style="color:#fff">Open</a><img src="__CARGO_SUMMARY_IMAGE__" width="640">'
        self.assertEqual(remove_active_content(safe), safe)
