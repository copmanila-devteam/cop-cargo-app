"""Release 1.24.73: the write-only Brevo key and the test email."""
import json
import re
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.brevo_key import brevo_api_key
from ops_reports.models import AuditLog, ServerSetting
from ops_reports.reauth import REAUTH_SESSION_KEY

PAGE_KEY = "xkeysib-" + "a1" * 32 + "-Zz9Yy8Xx7Ww6Vv5"


@override_settings(BREVO_API_KEY="")
class BrevoKeyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(pk=1, defaults={"name": "Campus Main"})  # accounts default to campus 1
        cls.system_admin = get_user_model().objects.create_superuser(email="brevo@example.test", password="Api-test-Passw0rd!")

    def sign_in(self, confirmed=True):
        self.client.force_login(self.system_admin)
        if confirmed:
            session = self.client.session
            session[REAUTH_SESSION_KEY] = timezone.now().timestamp()
            session.save()

    def save_key(self, key):
        return self.client.post(reverse("ops-reports-brevo-key-api"), json.dumps({"api_key": key}), content_type="application/json")

    def test_saving_needs_the_password_again(self):
        self.sign_in(confirmed=False)
        answer = self.save_key(PAGE_KEY)
        self.assertEqual((answer.status_code, answer.json()["reauth_required"]), (403, True))
        self.assertEqual(brevo_api_key(), "")

    def test_key_is_encrypted_never_returned_and_removable(self):
        self.sign_in()
        answer = self.save_key(PAGE_KEY)
        self.assertEqual(answer.status_code, 200, answer.content)
        self.assertEqual(brevo_api_key(), PAGE_KEY)
        self.assertNotIn(PAGE_KEY, ServerSetting.objects.get(key="BREVO_API_KEY").value)
        page = self.client.get(reverse("ops-reports-server-settings-api"))
        self.assertNotIn(PAGE_KEY.encode(), answer.content + page.content)
        self.assertEqual(page.json()["brevo"], {"is_set": True, "source": "page", "ends_with": PAGE_KEY[-4:]})
        self.assertNotIn(PAGE_KEY, str(list(AuditLog.objects.values())))
        self.save_key("")
        self.assertEqual(brevo_api_key(), "")
        self.assertEqual(self.save_key("two words").status_code, 400)

    def test_test_email_uses_the_saved_key_and_reports_refusals(self):
        self.sign_in()
        test_url = reverse("ops-reports-brevo-test-api")
        self.assertEqual(self.client.post(test_url).status_code, 400)  # no key yet
        self.save_key(PAGE_KEY)
        accepted = MagicMock(status=201)
        accepted.__enter__.return_value = accepted
        with patch("urllib.request.urlopen", return_value=accepted) as urlopen:
            self.assertEqual(self.client.post(test_url).json(), {"sent_to": "brevo@example.test"})
        self.assertEqual(urlopen.call_args[0][0].get_header("Api-key"), PAGE_KEY)
        with patch("urllib.request.urlopen", side_effect=TimeoutError("slow")):
            refused = self.client.post(test_url)
        self.assertEqual(refused.status_code, 502)
        self.assertIn("Could not reach Brevo", refused.json()["error"])



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_74.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
