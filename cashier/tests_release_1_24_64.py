"""Release 1.24.64: old phones, touch screens, words under the menu icons, 12px text."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

FRONTEND = Path(settings.BASE_DIR) / "ops_reports" / "frontend"


def read(relative_path):
    return (FRONTEND / relative_path).read_text(encoding="utf-8")


class OldPhoneAndTouchTests(SimpleTestCase):
    def test_build_makes_a_copy_for_old_browsers(self):
        self.assertIn("chrome >= 49", read("vite.config.ts"))
        self.assertIn("@vitejs/plugin-legacy", json.loads(read("package.json"))["devDependencies"])

    def test_no_text_is_set_below_12px(self):
        small_text = re.findall(r"font(?:-size)?\s*:[^;{}]*?(?<![\d.])(?:[0-9]|1[01])(?:\.\d+)?px", read("src/styles.css"))
        self.assertEqual(small_text, [])

    def test_touch_screens_and_menu_words(self):
        self.assertIn("(pointer:coarse)", read("src/styles.css"))
        self.assertIn("NAV_SHORT_WORDS", read("src/components/Sidebar.tsx"))
        # The exact version is checked by the newest release test file (tests_release_1_24_65.py).
