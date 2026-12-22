"""Release 1.24.62: the user guide shows each person only the steps for their own role."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from cashier.user_guide_views import load_all_guide_roles

STATIC_GUIDE_FOLDER = Path(settings.BASE_DIR) / "static" / "user-guide"
PASSWORD = "Guide-test-Passw0rd!"


def step_ids_of(role_name):
    return [step["id"] for role in load_all_guide_roles() if role["name"] == role_name for step in role["steps"]]


class RoleOnlyUserGuideTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        campus = Campus.objects.create(name="Guide Test Campus")
        cls.leader = user_model.objects.create_user(email="guide-leader@example.test", password=PASSWORD, type="LE", campus=campus)
        cls.pastor = user_model.objects.create_user(email="guide-pastor@example.test", password=PASSWORD, type="PTR", campus=campus)
        cls.system_admin = user_model.objects.create_user(email="guide-sysadmin@example.test", password=PASSWORD, type="FI", campus=campus, is_superuser=True)

    def signed_in_client(self, user):
        client = Client()
        client.force_login(user)
        return client

    def role_names_in_steps(self, client):
        return [role["name"] for role in client.get("/user-guide/steps.json").json()["roles"]]

    def test_signed_out_visitor_gets_no_role_steps(self):
        self.assertEqual(Client().get("/user-guide/steps.json").status_code, 403)

    def test_sign_in_page_gets_only_the_general_steps(self):
        roles = Client().get("/user-guide/general.json").json()["roles"]
        self.assertEqual([role["name"] for role in roles], ["Everyone"])

    def test_leader_sees_leader_steps_only(self):
        self.assertEqual(self.role_names_in_steps(self.signed_in_client(self.leader)), ["Leader"])

    def test_pastor_sees_pastor_steps_only(self):
        self.assertEqual(self.role_names_in_steps(self.signed_in_client(self.pastor)), ["Pastor"])

    def test_system_admin_sees_the_admin_steps(self):
        self.assertEqual(self.role_names_in_steps(self.signed_in_client(self.system_admin)), ["Admin"])

    def test_picture_of_own_role_opens(self):
        response = self.signed_in_client(self.leader).get(f"/user-guide/img/{step_ids_of('Leader')[0]}.webp")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/webp")
        self.assertIn("private", response["Cache-Control"])

    def test_picture_of_another_role_is_not_found(self):
        leader_client = self.signed_in_client(self.leader)
        for role_name in ("Pastor", "Finance", "Accountant", "Admin", "Management"):
            response = leader_client.get(f"/user-guide/img/{step_ids_of(role_name)[0]}.webp")
            self.assertEqual(response.status_code, 404, role_name)

    def test_signed_out_visitor_cannot_open_role_pictures(self):
        self.assertEqual(Client().get(f"/user-guide/img/{step_ids_of('Admin')[0]}.webp").status_code, 404)
        self.assertEqual(Client().get(f"/user-guide/img/{step_ids_of('Everyone')[0]}.webp").status_code, 200)

    def test_guide_page_needs_sign_in_and_has_a_back_button(self):
        self.assertEqual(Client().get("/user-guide/").status_code, 302)
        page = self.signed_in_client(self.leader).get("/user-guide/")
        self.assertContains(page, "steps for your account")
        self.assertContains(page, 'id="guide-back"')

    def test_sign_in_help_shows_the_general_steps(self):
        page = Client().get("/login/").content.decode()
        self.assertIn('data-login-help-go="howto"', page)
        self.assertIn("/user-guide/general.json", page)

    def test_steps_and_pictures_are_no_longer_in_the_static_folder(self):
        self.assertFalse((STATIC_GUIDE_FOLDER / "steps.json").exists())
        self.assertFalse((STATIC_GUIDE_FOLDER / "img").exists())
        self.assertIn("/user-guide/", (STATIC_GUIDE_FOLDER / "index.html").read_text(encoding="utf-8"))

    def test_signing_out_erases_the_saved_guide(self):
        worker = (Path(settings.BASE_DIR) / "static" / "js" / "service-worker.js").read_text(encoding="utf-8")
        self.assertIn("await caches.delete(GUIDE_CACHE);", worker)


class StepWindowOnPhonesTests(TestCase):
    def test_every_step_has_a_show_me_link_to_a_page_of_this_site(self):
        for role in load_all_guide_roles():
            for step in role["steps"]:
                self.assertTrue(step["link"].startswith("/") and not step["link"].startswith("//"), step["id"])

    def test_next_and_back_start_each_step_at_the_top(self):
        script = (STATIC_GUIDE_FOLDER / "guide.js").read_text(encoding="utf-8")
        self.assertIn("modalScrollBox.scrollTop = 0;", script)
        self.assertIn("showShowMeLink(currentStep.link);", script)

    def test_step_window_has_show_me_and_a_scroll_area(self):
        user = get_user_model().objects.create_user(email="guide-window@example.test", password=PASSWORD, type="LE", campus=Campus.objects.create(name="Window Campus"))
        client = Client()
        client.force_login(user)
        page = client.get("/user-guide/").content.decode()
        self.assertIn('id="guide-show-me"', page)
        self.assertIn('id="guide-modal-scroll"', page)


class StepInstructionsTests(TestCase):
    def test_every_step_has_numbered_instructions(self):
        for role in load_all_guide_roles():
            for step in role["steps"]:
                self.assertGreaterEqual(len(step["instructions"]), 2, step["id"])

    def test_bold_marks_are_always_closed(self):
        for role in load_all_guide_roles():
            for step in role["steps"]:
                for text in [step["caption"], step.get("note", ""), *step["instructions"]]:
                    self.assertEqual(text.count("**") % 2, 0, f"{step['id']}: {text}")

    def test_step_ids_are_not_repeated(self):
        step_ids = [step["id"] for role in load_all_guide_roles() for step in role["steps"]]
        self.assertEqual(len(step_ids), len(set(step_ids)))


class VersionMilestoneTests(TestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file.
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
