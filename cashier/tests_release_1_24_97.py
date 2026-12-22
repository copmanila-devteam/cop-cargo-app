"""Release 1.24.97: Accounting is view only."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class AccountingViewOnlyTests(SimpleTestCase):
    def test_accounting_has_no_write_access_by_default(self):
        from ops_reports.permissions import PERMISSION_BY_CODE
        from cashier.remarks_views import REMARK_WRITER_ROLES
        for definition in PERMISSION_BY_CODE.values():
            if definition.code != "view_fares":
                self.assertNotIn("ACNT", definition.default_roles, definition.code)
        self.assertNotIn("ACNT", REMARK_WRITER_ROLES)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_98.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
