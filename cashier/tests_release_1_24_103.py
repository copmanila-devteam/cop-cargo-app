"""Release 1.24.103: every user guide step says why it matters, each role has a FAQ, and the guide greets the reader."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from cashier.user_guide_views import load_all_guide_roles, reader_of

PASSWORD = "Guide-test-Passw0rd!"


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")


def step_by_id(step_id):
    return next(step for role in load_all_guide_roles() for step in role["steps"] if step["id"] == step_id)


class GuideContentTests(SimpleTestCase):
    def test_every_step_has_a_case(self):
        for role in load_all_guide_roles():
            for step in role["steps"]:
                self.assertTrue(20 <= len(step.get("why", "")) <= 320, step["id"])

    def test_every_role_has_questions_about_its_own_steps(self):
        for role in load_all_guide_roles():
            step_ids = {step["id"] for step in role["steps"]}
            self.assertTrue(5 <= len(role.get("faq", [])) <= 8, role["name"])
            for entry in role["faq"]:
                self.assertIn(entry["step_id"], step_ids)
                self.assertTrue(entry["question"].endswith("?"), entry["question"])
                self.assertTrue(entry["answer"], entry["question"])

    def test_verify_step_no_longer_sends_cashier_to_the_code(self):
        step = step_by_id("cashier-verify")
        self.assertNotIn("Voucher** column", step["note"])
        self.assertIn("Capital and small letters", step["note"])

    def test_sign_in_steps_use_the_current_button_names(self):
        self.assertIn("Press **Sign in**.", step_by_id("sign-in")["instructions"])
        self.assertIn("**Create account**", " ".join(step_by_id("create-account")["instructions"]))
        self.assertIn("**Forgot password?**", " ".join(step_by_id("forgot-password")["instructions"]))
        self.assertIn("**Download app**", " ".join(step_by_id("install-app")["instructions"]))


class GuideReaderTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        campus = Campus.objects.create(name="Marikina")
        cls.leader = user_model.objects.create_user(email="case-leader@example.test", password=PASSWORD, type="LE", campus=campus, first_name="Ana")
        cls.system_admin = user_model.objects.create_user(email="case-admin@example.test", password=PASSWORD, type="FI", is_superuser=True)

    def signed_in_client(self, user):
        client = Client()
        client.force_login(user)
        return client

    def test_reader_is_the_signed_in_person(self):
        data = self.signed_in_client(self.leader).get("/user-guide/steps.json").json()
        self.assertEqual(data["reader"], {"first_name": "Ana", "role": "Leader", "campus": "Marikina"})

    def test_missing_name_and_campus_are_empty(self):
        # Accounts get campus 1 by default, so clear it in memory to cover an account without one.
        self.system_admin.campus = None
        self.assertEqual(reader_of(self.system_admin), {"first_name": "", "role": "Admin", "campus": ""})

    def test_sign_in_help_has_no_reader(self):
        self.assertNotIn("reader", Client().get("/user-guide/general.json").json())

    def test_guide_page_has_greeting_case_and_questions(self):
        page = self.signed_in_client(self.leader).get("/user-guide/").content.decode()
        for element_id in ("guide-greeting", "guide-modal-why", "guide-tab-steps", "guide-tab-faq", "guide-faq-search", "guide-faq"):
            self.assertIn(f'id="{element_id}"', page)


class GuideScreenTests(SimpleTestCase):
    def test_case_is_labelled_as_an_example(self):
        self.assertIn("Why this matters (example)", source("static", "user-guide", "guide-step.js"))

    def test_sign_in_help_shows_the_case_and_questions(self):
        page = source("templates", "partials", "login_help.html")
        self.assertIn('id="login-help-wizard-why"', page)
        self.assertIn('id="login-help-faq"', page)

    def test_saved_copy_is_replaced(self):
        self.assertIn("cargo-guide-v4", source("static", "user-guide", "guide.js"))
        self.assertIn("cargo-guide-v4", source("static", "js", "service-worker.js"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact number moves with each release; this one only needs every place to agree.
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)


def faq_answer(question_start):
    return next(entry["answer"] for role in load_all_guide_roles() for entry in role["faq"] if entry["question"].startswith(question_start))


class GuideMatchesAppTests(SimpleTestCase):
    """Wording found by review to contradict the app."""

    def test_menu_and_button_names(self):
        self.assertIn("**Trip Approvals**", step_by_id("management-approvals")["instructions"][0])
        self.assertIn("**Details**", step_by_id("cashier-actions")["instructions"][-1])
        for step_id in ("pastor-check-trip", "cashier-record", "admin-change-row"):
            self.assertIn("Expand", step_by_id(step_id)["caption"])

    def test_claims_the_app_does_not_support_are_gone(self):
        self.assertNotIn("Leader knows", step_by_id("pastor-reject")["why"])
        self.assertNotIn("verified records", step_by_id("cashier-payouts")["why"])
        self.assertIn("approved", step_by_id("pastor-history")["caption"])
        self.assertIn("Rejected trips are not listed", faq_answer("Where are the trips"))
        self.assertIn("fare", faq_answer("Why did my trip get no subsidy"))
        self.assertIn("fare", faq_answer("Why does a trip show zero"))
        for step_id in ("pastor-roster", "management-roster", "management-liveboard"):
            self.assertIn("waiting for approval", step_by_id(step_id)["why"])

    def test_readers_are_told_pictures_may_differ(self):
        for name in ("user_guide.html", "partials/login_help.html"):
            self.assertIn("Pictures may look different on your screen.", source("templates", *name.split("/")))
