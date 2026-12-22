"""Release 1.24.80: Pastor with Cashier work."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from cashier.release_notes_data import RELEASES
from django.contrib.auth import get_user_model
from cashier.models import Campus
from ops_reports.models import UserPermission
from ops_reports.views import _hides_amounts


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class PastorCashierTests(TestCase):
    def test_amounts_show_only_for_a_pastor_with_voucher_releases(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        pastor = get_user_model().objects.create_user(email="pastor@example.org", password="correct-horse", type="PTR", campus=campus)
        self.assertTrue(_hides_amounts(pastor))
        UserPermission.objects.create(user=pastor, permission="release_vouchers", allowed=True)
        self.assertFalse(_hides_amounts(pastor))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_81.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
