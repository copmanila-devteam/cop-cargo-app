"""Release 1.24.57: the user guide has its steps and pictures, and is linked from the app."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

GUIDE_FOLDER = Path(settings.BASE_DIR) / "static" / "user-guide"
ROLE_NAMES = ["Everyone", "Pastor", "Finance", "Leader", "Accountant", "Admin", "Management"]


class UserGuideContentTests(SimpleTestCase):
    def setUp(self):
        self.roles = json.loads((GUIDE_FOLDER / "steps.json").read_text(encoding="utf-8"))["roles"]

    def test_every_role_is_listed_in_order_and_has_steps(self):
        self.assertEqual([role["name"] for role in self.roles], ROLE_NAMES)
        for role in self.roles:
            self.assertGreaterEqual(len(role["steps"]), 3, role["name"])

    def test_every_step_picture_exists_and_is_small(self):
        for role in self.roles:
            for step in role["steps"]:
                self.assertTrue(step["title"] and step["caption"])
                picture = GUIDE_FOLDER / "img" / Path(step["image"]).name
                self.assertTrue(step["image"].startswith("/static/user-guide/img/") and picture.suffix == ".webp")
                self.assertTrue(picture.is_file(), step["image"])
                self.assertLess(picture.stat().st_size, 80_000, step["image"])

    def test_pictures_show_no_localhost_address(self):
        for role in self.roles:
            for step in role["steps"]:
                self.assertNotIn("127.0.0.1", step["caption"] + step["title"])

    def test_guide_is_linked_from_footer_and_sign_in_help(self):
        templates = Path(settings.BASE_DIR) / "templates" / "partials"
        for name in ("site_footer.html", "login_help.html"):
            self.assertIn("/static/user-guide/index.html", (templates / name).read_text(encoding="utf-8"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_58.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
