"""Release 1.24.104: fresh user guide pictures, and phone pictures for every role that used to show computer screens."""
import re
import struct
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, SimpleTestCase, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from cashier.user_guide_views import PICTURE_FOLDER, load_all_guide_roles

PASSWORD = "Guide-test-Passw0rd!"
ROLES_WITH_COMPUTER_PICTURES = ("Pastor", "Finance", "Accountant", "Admin", "Management")


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")


def steps_of(role_name):
    return next(role["steps"] for role in load_all_guide_roles() if role["name"] == role_name)


def is_portrait(picture_path):
    """Read width and height from a lossy WebP header, without an image library."""
    header = picture_path.read_bytes()[:30]
    width, height = (value & 0x3FFF for value in struct.unpack("<HH", header[26:30]))
    return height > width


class PhonePictureContentTests(SimpleTestCase):
    def test_every_computer_step_also_has_a_phone_picture(self):
        for role_name in ROLES_WITH_COMPUTER_PICTURES:
            for step in steps_of(role_name):
                self.assertEqual(step.get("phoneImage"), f"/user-guide/img/{step['id']}-phone.webp", step["id"])
                self.assertFalse(is_portrait(PICTURE_FOLDER / f"{step['id']}.webp"), step["id"])
                self.assertTrue(is_portrait(PICTURE_FOLDER / f"{step['id']}-phone.webp"), step["id"])

    def test_leader_and_sign_in_pictures_are_already_phone_pictures(self):
        for role_name in ("Everyone", "Leader"):
            for step in steps_of(role_name):
                self.assertNotIn("phoneImage", step)
                self.assertTrue(is_portrait(PICTURE_FOLDER / f"{step['id']}.webp"), step["id"])


class PhonePictureAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()
        campus = Campus.objects.create(name="Marikina")
        cls.leader = user_model.objects.create_user(email="phone-leader@example.test", password=PASSWORD, type="LE", campus=campus)
        cls.accountant = user_model.objects.create_user(email="phone-accountant@example.test", password=PASSWORD, type="ACNT", campus=campus)

    def status_for(self, user, picture_name):
        client = Client()
        if user:
            client.force_login(user)
        return client.get(f"/user-guide/img/{picture_name}.webp").status_code

    def test_phone_picture_follows_the_same_role_rule(self):
        step_id = steps_of("Accountant")[0]["id"]
        self.assertEqual(self.status_for(self.accountant, f"{step_id}-phone"), 200)
        self.assertEqual(self.status_for(self.leader, f"{step_id}-phone"), 404)
        self.assertEqual(self.status_for(None, f"{step_id}-phone"), 404)

    def test_no_phone_picture_means_not_found(self):
        self.assertEqual(self.status_for(self.leader, f"{steps_of('Leader')[0]['id']}-phone"), 404)


class PhonePictureClientTests(SimpleTestCase):
    def test_guide_shows_the_phone_picture_on_a_narrow_screen(self):
        script = source("static", "user-guide", "guide.js")
        self.assertIn("(max-width: 575.98px)", script)
        self.assertIn("modalImage.src = pictureFor(currentStep);", script)

    def test_offline_copy_keeps_both_pictures(self):
        self.assertIn("step.phoneImage", source("static", "user-guide", "guide.js").split("async function saveGuideForOffline")[1])

    def test_saved_copy_with_old_pictures_is_replaced(self):
        self.assertIn("cargo-guide-v4", source("static", "user-guide", "guide.js"))
        self.assertIn("cargo-guide-v4", source("static", "js", "service-worker.js"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_105.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
