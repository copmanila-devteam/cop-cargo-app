"""Release 1.24.74: Leaders are told with a toast that a member invite was sent."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


class InviteToastTests(SimpleTestCase):
    def test_leader_pages_load_the_toast_look_and_the_toast_is_announced_once(self):
        root = Path(settings.BASE_DIR)
        self.assertIn("css/toast.css", (root / "templates" / "base.html").read_text(encoding="utf-8"))
        script = (root / "static" / "js" / "leader-claims-badge.js").read_text(encoding="utf-8")
        self.assertIn("if (waitingCount > seenCount) showInviteToast(sentence);", script)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_75.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
