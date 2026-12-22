"""Release 1.24.77: one View per row, and record details as a sidebar on computers."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


class OneViewTests(SimpleTestCase):
    def source(self, name):
        return (Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src" / name).read_text(encoding="utf-8")

    def test_record_details_use_the_sidebar_and_approval_rows_open_them(self):
        records = self.source("pages/Records.tsx")
        self.assertIn('role="button" onClick={() => setViewedBooking(booking)}', records)
        for name in ("pages/Records.tsx", "pages/Issues.tsx", "components/ProofModal.tsx", "components/RowForm.tsx"):
            self.assertIn("modal-back as-side", self.source(name), name)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_78.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
