"""Release 1.24.21: sign-in analytics (who signed in last, on what device and browser, how), kept one year."""
import json
import re
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.models import LoginAttempt
from ops_reports.sign_in_analytics import SIGN_INS_KEPT_DAYS, delete_old_sign_ins, describe_browser

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
PASSWORD = "correct-horse-battery"
ANDROID_CHROME = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
IPHONE_SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
WINDOWS_EDGE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
IPAD_SAFARI = "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1"
SIGN_INS_URL = "/reports/api/sign-ins/"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password=PASSWORD, type=user_type, campus=campus, **extra_fields)


class DescribeBrowserTests(SimpleTestCase):
    def test_device_browser_and_system_are_read_from_the_browser_description(self):
        expected = {
            ANDROID_CHROME: ("Phone", "Chrome on Android"), IPHONE_SAFARI: ("Phone", "Safari on iPhone"), WINDOWS_EDGE: ("Computer", "Edge on Windows"),
            IPAD_SAFARI: ("Tablet", "Safari on iPad"), "": ("", "Not recorded"), "curl/8.5.0": ("Computer", "Other browser on Other system"),
        }
        for user_agent, (device, label) in expected.items():
            described = describe_browser(user_agent)
            self.assertEqual((described["device"], described["label"]), (device, label), user_agent)


class SignInRecordTests(TestCase):
    def setUp(self):
        cache.clear()
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True, first_name="Ana", last_name="Cruz")

    def sign_in(self, email, password, user_agent, address="203.0.113.9"):
        return self.client.post(reverse("login-cargo"), {"username": email, "email": email, "password": password}, HTTP_USER_AGENT=user_agent, REMOTE_ADDR=address)

    def test_a_successful_sign_in_keeps_the_account_browser_and_method(self):
        self.sign_in("leader@example.org", PASSWORD, ANDROID_CHROME)
        record = LoginAttempt.objects.get(success=True)
        self.assertEqual((record.user, record.email, record.browser, record.method, record.ip), (self.leader, "leader@example.org", ANDROID_CHROME, "password", "203.0.113.9"))

    def test_a_failed_sign_in_keeps_the_browser_but_no_account(self):
        self.sign_in("leader@example.org", "wrong-password", IPHONE_SAFARI)
        record = LoginAttempt.objects.get(success=False)
        self.assertEqual((record.user, record.browser), (None, IPHONE_SAFARI))

    def test_a_very_long_browser_description_is_cut_to_fit(self):
        self.sign_in("leader@example.org", PASSWORD, "B" * 900)
        self.assertEqual(len(LoginAttempt.objects.get(success=True).browser), 400)

    def test_records_older_than_a_year_are_deleted(self):
        old_record = LoginAttempt.objects.create(email="old@example.org", success=True)
        LoginAttempt.objects.filter(pk=old_record.pk).update(at=timezone.now() - timedelta(days=SIGN_INS_KEPT_DAYS + 1))
        kept_record = LoginAttempt.objects.create(email="kept@example.org", success=True)
        LoginAttempt.objects.filter(pk=kept_record.pk).update(at=timezone.now() - timedelta(days=SIGN_INS_KEPT_DAYS - 1))
        self.assertEqual(delete_old_sign_ins(), 1)
        self.assertEqual(list(LoginAttempt.objects.values_list("email", flat=True)), ["kept@example.org"])
        self.assertEqual(SIGN_INS_KEPT_DAYS, 365)

    def test_old_records_go_when_someone_signs_in(self):
        old_record = LoginAttempt.objects.create(email="old@example.org", success=True)
        LoginAttempt.objects.filter(pk=old_record.pk).update(at=timezone.now() - timedelta(days=400))
        self.sign_in("leader@example.org", PASSWORD, ANDROID_CHROME)
        self.assertFalse(LoginAttempt.objects.filter(email="old@example.org").exists())

    def test_a_problem_report_says_how_and_on_what_the_person_signed_in(self):
        self.sign_in("leader@example.org", PASSWORD, ANDROID_CHROME)
        response = self.client.post("/reports/api/issues/report/", json.dumps({"subject": "Slow page", "message": "It takes long."}), content_type="application/json")
        self.assertEqual(response.status_code, 201)
        from ops_reports.models import IssueMessage
        self.assertIn("Sign-in method: Email and password. Signed in on: Phone, Chrome on Android", IssueMessage.objects.get().body)


class SignInsPageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.system_admin = make_user("sysadmin@example.org", "ADMIN", is_superuser=True, first_name="Sam", last_name="Admin")
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True, first_name="Ana", last_name="Cruz")
        self.never = make_user("never@example.org", "FI", first_name="Nora", last_name="New")
        LoginAttempt.objects.create(email="leader@example.org", user=self.leader, success=True, browser=WINDOWS_EDGE, ip="198.51.100.4")
        newest = LoginAttempt.objects.create(email="leader@example.org", user=self.leader, success=True, browser=ANDROID_CHROME, ip="203.0.113.9")
        LoginAttempt.objects.filter(pk=newest.pk).update(at=timezone.now() + timedelta(seconds=5))
        LoginAttempt.objects.create(email="Leader@Example.org", success=False, browser=IPHONE_SAFARI, ip="203.0.113.77")
        old_failure = LoginAttempt.objects.create(email="leader@example.org", success=False)
        LoginAttempt.objects.filter(pk=old_failure.pk).update(at=timezone.now() - timedelta(days=45))

    def test_each_account_shows_its_last_sign_in_and_the_counts_of_thirty_days(self):
        self.client.force_login(self.system_admin)
        answer = self.client.get(SIGN_INS_URL).json()
        people = {person["email"]: person for person in answer["people"]}
        leader = people["leader@example.org"]
        self.assertEqual((leader["name"], leader["role"], leader["device"], leader["browser"], leader["method"]), ("Ana Cruz", "Leader", "Phone", "Chrome on Android", "Email and password"))
        self.assertEqual((leader["sign_ins_30_days"], leader["failed_30_days"]), (2, 1))
        self.assertTrue(leader["last_sign_in"] and leader["last_failed"])
        never = people["never@example.org"]
        self.assertEqual((never["last_sign_in"], never["browser"], never["device"], never["sign_ins_30_days"]), ("", "Not recorded", "", 0))
        self.assertEqual(people["sysadmin@example.org"]["role"], "System Admin")
        self.assertEqual((answer["kept_days"], answer["recent_days"]), (365, 30))

    def test_latest_tries_show_the_email_typed_the_result_and_the_address(self):
        self.client.force_login(self.system_admin)
        latest = self.client.get(SIGN_INS_URL).json()["latest"]
        failed = next(one_try for one_try in latest if not one_try["succeeded"] and one_try["address"])
        self.assertEqual((failed["email"], failed["device"], failed["browser"], failed["address"]), ("Leader@Example.org", "Phone", "Safari on iPhone", "203.0.113.77"))
        self.assertEqual(latest[0]["browser"], "Chrome on Android")

    def test_only_people_who_may_open_the_audit_log_get_it(self):
        for user in (self.leader, self.never, make_user("pastor@example.org", "PTR")):
            self.client.force_login(user)
            self.assertEqual(self.client.get(SIGN_INS_URL).status_code, 403, user.email)
        self.client.logout()
        self.assertEqual(self.client.get(SIGN_INS_URL).status_code, 302)

    def test_reports_app_has_the_page_under_the_audit_permission(self):
        routes = (FRONTEND_FOLDER / "src" / "routes.ts").read_text(encoding="utf-8")
        self.assertIn("signins:     { title: 'Sign-ins', label: 'Sign-ins', component: SignIns, nav: 'foryou', anyPermission: ['view_audit'] },", routes)
        page = (FRONTEND_FOLDER / "src" / "pages" / "SignIns.tsx").read_text(encoding="utf-8")
        for expected in ("Latest sign-in tries", "Never signed in", "<CardTables>", "fetchSignIns()"):
            self.assertIn(expected, page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_22.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
