"""Release 1.24.71: readability pass on older modules. No web address changed."""
import ast
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


class ReadableNameTests(SimpleTestCase):
    def test_caught_errors_are_named_in_full(self):
        for name in ("cashier/views.py", "Account/views.py"):
            tree = ast.parse((Path(settings.BASE_DIR) / name).read_text(encoding="utf-8"))
            short = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler) and node.name == "e"]
            self.assertEqual(short, [], name)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_72.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
