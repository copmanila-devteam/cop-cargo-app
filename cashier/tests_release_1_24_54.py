"""Release 1.24.54: endpoint health check."""
import io
import json
import re
import urllib.error
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import make_user
from ops_reports import alert_feed, endpoint_checks
from ops_reports.models import EndpointCheck
from ops_reports.reauth import REAUTH_SESSION_KEY

FRONTEND_SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"
URLOPEN = "ops_reports.endpoint_checks.urllib.request.urlopen"


class FakeAnswer(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *problem):
        return False


class CheckOneEndpointTests(TestCase):
    def setUp(self):
        EndpointCheck.objects.all().delete()  # the two rows the database update adds
        self.endpoint = EndpointCheck.objects.create(name="Sign-in page", url="https://example.org/login/")

    def test_an_answer_is_ok_with_its_time(self):
        with mock.patch(URLOPEN, return_value=FakeAnswer(b"<html>")) as opened:
            endpoint_checks.check_endpoint(self.endpoint)
        self.endpoint.refresh_from_db()
        self.assertEqual(self.endpoint.last_status, "ok")
        self.assertRegex(self.endpoint.last_detail, r"^Answered 200 in \d+ ms\.$")
        self.assertIsNotNone(self.endpoint.last_checked_at)
        self.assertEqual(opened.call_args.kwargs["timeout"], endpoint_checks.TIMEOUT_SECONDS)

    def test_a_slow_answer_needs_attention(self):
        with mock.patch(URLOPEN, return_value=FakeAnswer(b"")), mock.patch.object(endpoint_checks.time, "monotonic", side_effect=[0.0, 4.2]):
            endpoint_checks.check_endpoint(self.endpoint)
        self.assertEqual((self.endpoint.last_status, self.endpoint.last_response_ms), ("warn", 4200))

    def test_an_error_page_and_no_answer_are_problems(self):
        error_page = urllib.error.HTTPError(self.endpoint.url, 503, "Service Unavailable", None, None)
        for problem, expected_detail in ((error_page, "Answered with error 503."), (urllib.error.URLError("timed out"), "No answer: timed out")):
            with mock.patch(URLOPEN, side_effect=problem):
                endpoint_checks.check_endpoint(self.endpoint)
            self.assertEqual((self.endpoint.last_status, self.endpoint.last_detail), ("fail", expected_detail))

    def test_only_web_addresses_are_opened(self):
        self.endpoint.url = "file:///etc/passwd"
        with mock.patch(URLOPEN) as opened:
            endpoint_checks.check_endpoint(self.endpoint)
        opened.assert_not_called()
        self.assertEqual(self.endpoint.last_status, "fail")

    def test_only_due_and_enabled_addresses_are_checked(self):
        EndpointCheck.objects.create(name="Switched off", url="https://example.org/off/", is_enabled=False)
        with mock.patch(URLOPEN, return_value=FakeAnswer(b"")) as opened:
            self.assertEqual(endpoint_checks.run_endpoint_checks(), 1)
            self.assertEqual(endpoint_checks.run_endpoint_checks(), 0)
            self.assertEqual(endpoint_checks.run_endpoint_checks(force=True), 1)
        self.assertEqual(opened.call_count, 2)


class EndpointPagesTests(TestCase):
    def setUp(self):
        EndpointCheck.objects.all().delete()
        self.admin = make_user("admin@example.org", "ADMIN", is_superuser=True)
        self.client.force_login(self.admin)
        session = self.client.session
        session[REAUTH_SESSION_KEY] = timezone.now().timestamp()
        session.save()
        self.endpoint = EndpointCheck.objects.create(name="Sign-in page", url="https://example.org/login/", last_status="fail", last_detail="No answer: timed out", last_checked_at=timezone.now())

    def test_system_health_lists_each_endpoint_without_opening_it(self):
        with mock.patch(URLOPEN) as opened:
            checks = {check["check"]: check for check in self.client.get("/reports/api/health/").json()["checks"]}
        opened.assert_not_called()
        self.assertEqual(checks["Endpoint: Sign-in page"]["status"], "fail")
        self.assertIn("https://example.org/login/", checks["Endpoint: Sign-in page"]["detail"])

    def test_check_endpoints_now_opens_them_and_answers_with_the_list(self):
        with mock.patch(URLOPEN, return_value=FakeAnswer(b"")):
            answer = self.client.post("/reports/api/health/endpoints/run/", data="{}", content_type="application/json").json()
        self.assertEqual(answer["message"], "Checked 1 endpoint.")
        self.assertEqual({check["check"]: check["status"] for check in answer["checks"]}["Endpoint: Sign-in page"], "ok")

    def test_an_endpoint_that_does_not_answer_raises_one_urgent_alert(self):
        alert = [alert for alert in alert_feed.build_server_alerts() if alert["category"] == "endpoints"][0]
        self.assertEqual((alert["level"], alert["count"], alert["detail"], alert["link"]), ("bad", 1, "Sign-in page", "/reports/health/"))
        self.assertTrue(alert_feed.person_may_receive(self.admin, alert))
        self.assertFalse(alert_feed.person_may_receive(make_user("leader@example.org", "LE"), alert))
        EndpointCheck.objects.update(last_status="ok")
        self.assertEqual([alert for alert in alert_feed.build_server_alerts() if alert["category"] == "endpoints"], [])

    def test_the_list_is_kept_in_manage_data_by_the_system_admin(self):
        table = self.client.get("/reports/api/manage/endpoints/").json()
        self.assertEqual([field["name"] for field in table["fields"]], ["name", "url", "is_enabled"])
        created = self.client.post("/reports/api/manage/endpoints/", data=json.dumps({"name": "COP website", "url": "https://example.org/", "is_enabled": True}), content_type="application/json")
        self.assertEqual(created.status_code, 201, created.content)
        refused = self.client.post("/reports/api/manage/endpoints/", data=json.dumps({"name": "Bad", "url": "not a link", "is_enabled": True}), content_type="application/json")
        self.assertEqual(refused.status_code, 400)

    def test_database_update_adds_the_portals_own_pages(self):
        from importlib import import_module
        from django.apps import apps
        import_module("ops_reports.migrations.0008_endpoint_checks").add_own_pages(apps, None)
        self.assertEqual(sorted(EndpointCheck.objects.exclude(pk=self.endpoint.pk).values_list("name", flat=True)), ["CarGO app manifest", "CarGO sign-in page"])

    def test_system_health_page_has_the_button_and_the_scheduler_runs_the_checks(self):
        self.assertIn("Check endpoints now", (FRONTEND_SOURCE / "pages" / "SystemHealth.tsx").read_text(encoding="utf-8"))
        scheduler_source = (Path(settings.BASE_DIR) / "ops_reports" / "scheduler.py").read_text(encoding="utf-8")
        self.assertLess(scheduler_source.index("                run_endpoint_checks_job()"), scheduler_source.index("                run_alert_delivery()"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_55.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
