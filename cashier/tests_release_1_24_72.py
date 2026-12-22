"""Release 1.24.72: safe .env values on the Settings page, checked from save to use."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import EmailMessage
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from Account.brevo_email import build_brevo_payload
from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports import scheduler


class ServerSettingsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(pk=1, defaults={"name": "Campus Main"})  # accounts default to campus 1
        cls.system_admin = get_user_model().objects.create_superuser(email="settings@example.test", password="Api-test-Passw0rd!")

    def save(self, values):
        return self.client.post(reverse("ops-reports-server-settings-api"), json.dumps({"values": values}), content_type="application/json")

    def test_saved_values_are_used_and_emptying_returns_to_the_server(self):
        self.client.force_login(self.system_admin)
        answer = self.save({"BACKUP_INTERVAL_MINUTES": "90", "API_CHECK_SECONDS": "0",
                            "DEFAULT_FROM_EMAIL": "Fleet <fleet@example.test>", "IT_REQUEST_FORM_URL": "https://help.example.test/form"})
        self.assertEqual(answer.status_code, 200, answer.content)
        self.assertEqual(scheduler.backup_interval_seconds(), 90 * 60)
        self.assertEqual(scheduler.api_check_seconds(), 0)
        self.assertEqual(build_brevo_payload(EmailMessage("s", "b", to=["a@example.test"]))["sender"]["email"], "fleet@example.test")
        self.assertEqual(self.client.get(reverse("report-issue"))["Location"], "https://help.example.test/form")
        self.save({"BACKUP_INTERVAL_MINUTES": ""})
        self.assertEqual(scheduler.backup_interval_seconds(), settings.BACKUP_INTERVAL_MINUTES * 60)

    def test_unsafe_keys_and_bad_values_are_refused(self):
        self.client.force_login(self.system_admin)
        for values in ({"SECRET_KEY": "x"}, {"SITE_BASE_URL": "https://example.test"}, {"IT_REQUEST_FORM_URL": "javascript:alert(1)"},
                       {"BACKUP_KEEP_HOURLY": "0"}, {"ALERT_CHECK_MINUTES": "soon"}):
            self.assertEqual(self.save(values).status_code, 400, values)

    def test_a_leader_cannot_open_or_change_them(self):
        self.client.force_login(get_user_model().objects.create_user(email="leader-settings@example.test", password="Api-test-Passw0rd!", type="LE"))
        self.assertNotEqual(self.save({"ALERT_CHECK_MINUTES": "1"}).status_code, 200)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_73.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
