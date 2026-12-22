"""Release 1.24.63: voucher codes in any case, shown as issued; no user guide steps for the old Accounting page."""
import json
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from cashier.models import Campus, Cashier, Voucher
from cashier.user_guide_views import load_all_guide_roles


class VoucherCodeCaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        campus = Campus.objects.create(name="Voucher Test Campus")
        cls.finance = get_user_model().objects.create_user(
            email="voucher-finance@example.test", password="Voucher-test-Passw0rd!", type="FI", campus=campus)
        cls.booking = Cashier.objects.create(leader=cls.finance, date=date(2026, 12, 20), campus=campus)
        Voucher.objects.create(cashier=cls.booking, voucher_code="p732gtj")

    def verify(self, voucher_code):
        client = Client()
        client.force_login(self.finance)
        return client.post(f"/verify_voucher/{self.booking.pk}/", json.dumps({"voucher_code": voucher_code}),
                           content_type="application/json")

    def test_code_typed_in_capitals_is_accepted(self):
        self.assertEqual(self.verify("P732GTJ").status_code, 200)

    def test_wrong_code_is_still_refused(self):
        self.assertEqual(self.verify("p732gtk").status_code, 400)

    def test_trip_history_does_not_capitalise_codes(self):
        for name in ("attendees.css", "mobile_data_views.css"):
            css = (Path(settings.BASE_DIR) / "static" / "css" / name).read_text(encoding="utf-8")
            self.assertIn(".badge.font-monospace", css)


class OldAccountingGuideStepsTests(TestCase):
    def test_guide_no_longer_sends_anyone_to_the_old_accounting_page(self):
        links = [step.get("link") for role in load_all_guide_roles() for step in role["steps"]]
        self.assertNotIn("/accounting/", links)
        self.assertGreaterEqual(tuple(map(int, settings.APP_VERSION.split("."))), (1, 24, 63))  # compare as numbers, not text
