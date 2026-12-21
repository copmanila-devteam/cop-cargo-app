"""Release 1.24.48: What happened is optional in Report an issue."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import make_user
from ops_reports.models import Issue

PROJECT_ROOT = Path(settings.BASE_DIR)


class DescriptionIsOptionalTests(TestCase):
    def post(self, url, **report):
        return self.client.post(url, data=json.dumps(report), content_type="application/json")

    def test_a_signed_in_report_with_only_a_title_is_accepted(self):
        self.client.force_login(make_user("leader@example.org", "LE", is_active_leader=True))
        response = self.post("/reports/api/issues/report/", category="Other", subject="Cannot submit my trip", message="")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn("Cannot submit my trip", Issue.objects.get().subject)

    def test_a_report_from_the_sign_in_page_with_only_a_title_is_accepted(self):
        response = self.post("/reports/api/issues/report-anonymous/", category="Other", subject="Cannot sign in", email="someone@example.org")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Issue.objects.count(), 1)

    def test_the_title_is_still_needed(self):
        self.client.force_login(make_user("leader@example.org", "LE", is_active_leader=True))
        self.assertEqual(self.post("/reports/api/issues/report/", subject="", message="Something broke").status_code, 400)

    def test_every_form_says_optional_and_does_not_block_sending(self):
        page = self.client.get(reverse("login-cargo")).content.decode()
        self.assertIn('for="report-problem-message">What happened? <span class="text-muted fw-normal">(Optional)</span></label>', page)
        self.assertIn('for="issue-message">What happened? <span class="text-muted fw-normal">(Optional)</span></label>', (PROJECT_ROOT / "templates" / "report_issue.html").read_text(encoding="utf-8"))
        reports_page = (PROJECT_ROOT / "ops_reports" / "frontend" / "src" / "pages" / "ReportIssue.tsx").read_text(encoding="utf-8")
        self.assertIn("Details (optional)", reports_page)
        self.assertNotIn("!message.trim()", reports_page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_49.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
