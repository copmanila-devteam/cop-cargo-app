"""Release 1.24.60: Finance changes an amount with a remark; exports carry no usernames."""
import re
from pathlib import Path
from types import SimpleNamespace

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES
from cashier.remarks_views import remark_export_cells

SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


class AmountEditorTests(SimpleTestCase):
    def test_drawer_offers_the_editor_to_people_with_voucher_releases(self):
        drawer = (SOURCE / "components" / "RecordDrawer.tsx").read_text(encoding="utf-8")
        self.assertIn("['cashier', 'pastor'].includes(roleFromViewer(VIEWER))", drawer)
        self.assertIn("includes('release_vouchers')", drawer)
        self.assertIn("!openTrip.isCompleted", drawer)

    def test_editor_sends_the_amount_and_the_optional_remark(self):
        api = (SOURCE / "lib" / "api.ts").read_text(encoding="utf-8")
        self.assertIn("/update_amount/${cashierId}/", api)
        self.assertIn("amount_released: amountReleased, remarks", api)


class ExportWithoutUsernamesTests(SimpleTestCase):
    def test_django_export_cells_hold_the_remark_text_only(self):
        trip = SimpleNamespace(pk=3, remarks="")
        cells = remark_export_cells(trip, {3: {"FI": {"description": "Paid in full", "user_name": "copcashier@example.org"}}})
        self.assertEqual(cells[2], "Paid in full")

    def test_sheet_export_in_the_app_holds_the_remark_text_only(self):
        sheet = (SOURCE / "lib" / "xlsxio.ts").read_text(encoding="utf-8")
        self.assertIn("remark ? remark.text : ''", sheet)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_61.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
