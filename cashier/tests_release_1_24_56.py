"""Release 1.24.56: static user guide page, saved for offline use."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

# 1.24.62 moved the steps and pictures out of static/ so each person sees only their own role.
GUIDE_FOLDER = Path(settings.BASE_DIR) / "static" / "user-guide"
PRIVATE_GUIDE_FOLDER = Path(settings.BASE_DIR) / "cashier" / "user_guide"
ROLE_NAMES = ["Everyone", "Pastor", "Finance", "Leader", "Accountant", "Admin", "Management"]


def load_steps():
    return json.loads((PRIVATE_GUIDE_FOLDER / "steps.json").read_text(encoding="utf-8"))


class StaticUserGuideTests(SimpleTestCase):
    def test_guide_files_exist(self):
        for file_name in ("guide.js", "guide.css"):
            self.assertTrue((GUIDE_FOLDER / file_name).is_file(), file_name)
        self.assertTrue((PRIVATE_GUIDE_FOLDER / "steps.json").is_file())

    def test_steps_file_lists_every_role_in_order(self):
        self.assertEqual([role["name"] for role in load_steps()["roles"]], ROLE_NAMES)

    def test_every_step_has_a_title_caption_and_webp_picture(self):
        for role in load_steps()["roles"]:
            for step in role["steps"]:
                self.assertTrue(step["title"] and step["caption"])
                self.assertTrue(step["image"].endswith(".webp"))

    def test_service_worker_keeps_the_guide_cache(self):
        worker = (Path(settings.BASE_DIR) / "static" / "js" / "service-worker.js").read_text(encoding="utf-8")
        self.assertIn("const GUIDE_CACHE = 'cargo-guide-v2';", worker)
        self.assertIn("GUIDE_CACHE]", worker)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_57.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
