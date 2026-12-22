"""Release 1.24.69: the API check timer and history."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports import api_checks
from ops_reports.models import ApiCheckResult


class ApiHistoryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(pk=1, defaults={"name": "Campus Main"})  # accounts default to campus 1

    def test_a_run_is_kept_once_in_each_interval(self):
        self.assertTrue(api_checks.run_api_checks_if_due(30))
        self.assertFalse(api_checks.run_api_checks_if_due(30))
        self.assertEqual(ApiCheckResult.objects.count(), 5)
        self.assertEqual([len(api["points"]) for api in api_checks.api_history()], [1] * 5)

    def test_the_system_admin_reads_the_history(self):
        admin = get_user_model().objects.create_superuser(email="history@example.test", password="Api-test-Passw0rd!")
        self.client.force_login(admin)
        answer = self.client.get(reverse("ops-reports-api-history-api") + "?seconds=abc")
        self.assertEqual(answer.status_code, 200)
        self.assertEqual(len(answer.json()["history"]), 5)

    def test_others_are_refused(self):
        user = get_user_model().objects.create_user(email="leader-history@example.test", password="Api-test-Passw0rd!", type="LE")
        self.client.force_login(user)
        self.assertNotEqual(self.client.get(reverse("ops-reports-api-history-api")).status_code, 200)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_70.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
