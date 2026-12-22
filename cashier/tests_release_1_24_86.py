"""Release 1.24.86: Voucher code hidden from verifiers."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from cashier.release_notes_data import RELEASES
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from cashier.models import Campus, Cashier, Voucher
from cashier.voucher_visibility import HIDDEN_VOUCHER_TEXT, visible_voucher_code


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class VoucherVisibilityTests(TestCase):
    def test_verifiers_see_the_code_only_after_verifying(self):
        cache.clear()
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        users = get_user_model().objects
        cashier_user = users.create_user(email="cashier@example.org", password="correct-horse", type="FI", campus=campus)
        leader = users.create_user(email="leader@example.org", password="correct-horse", type="LE", campus=campus)
        today = timezone.localdate()
        trip = Cashier.objects.create(leader=leader, campus=campus, date=today, approved_by=cashier_user)
        Voucher.objects.create(cashier=trip, voucher_code="abc1234")
        self.client.force_login(cashier_user)

        def shown_code():
            cache.clear()
            return self.client.get("/reports/api/records/").json()["records"][0]["voucher"]

        self.assertEqual(shown_code(), HIDDEN_VOUCHER_TEXT)
        trip.completed = True
        trip.save()
        self.assertEqual(shown_code(), "abc1234")

    def test_every_old_page_answer_goes_through_the_rule(self):
        views = source("cashier", "views.py")
        self.assertEqual(views.count("'voucher': visible_voucher_code("), 4)
        self.assertEqual(visible_voucher_code("N/A", False, True), "N/A")
        self.assertEqual(visible_voucher_code("abc1234", False, False), "abc1234")



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_87.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
