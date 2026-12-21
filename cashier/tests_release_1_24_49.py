"""Release 1.24.49: Enter password button when the password window was closed."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_SOURCE = PROJECT_ROOT / "ops_reports" / "frontend" / "src"


def source_of(relative_path):
    return (FRONTEND_SOURCE / relative_path).read_text(encoding="utf-8")


class EnterPasswordButtonTests(SimpleTestCase):
    def test_button_text_matches_the_answer_of_the_portal(self):
        notice = source_of("components/PageNotLoaded.tsx")
        portal_answer = re.search(r'"error": "([^"]+)", "reauth_required": True', (PROJECT_ROOT / "ops_reports" / "reauth.py").read_text(encoding="utf-8")).group(1)
        self.assertIn(f"export const PASSWORD_NEEDED_TEXT = '{portal_answer}';", notice)
        self.assertIn("{needsPassword ? 'Enter password' : 'Try again'}", notice)

    def test_both_locked_pages_offer_the_button(self):
        self.assertIn("<PageNotLoaded text={errorText} onRetry={load} />", source_of("components/PermissionsPanel.tsx"))
        self.assertIn("<PageNotLoaded text={errorText} onRetry={() => { loadTables(); loadTable(); }} />", source_of("pages/ManageData.tsx"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_50.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
