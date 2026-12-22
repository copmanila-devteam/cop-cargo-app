"""Release 1.24.91: Verify vouchers in Operations Intelligence."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class VerifyVoucherWiringTests(SimpleTestCase):
    def test_record_window_offers_voucher_verification(self):
        drawer = source("ops_reports", "frontend", "src", "components", "RecordDrawer.tsx")
        self.assertIn("<VoucherVerifier", drawer)
        self.assertIn("includes('release_vouchers') && hasVoucher && !openTrip.isCompleted", drawer)
        self.assertIn("/verify_voucher/${cashierId}/", source("ops_reports", "frontend", "src", "lib", "api.ts"))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_92.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
