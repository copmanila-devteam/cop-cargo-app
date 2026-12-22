"""Release 1.24.79: Export follows the selected period."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from cashier.release_notes_data import RELEASES
from django.contrib.auth import get_user_model
from cashier.models import Campus


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class PeriodExportTests(TestCase):
    def test_export_accepts_a_date_range_or_a_week(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        pastor = get_user_model().objects.create_user(email="pastor@example.org", password="correct-horse", type="PTR", campus=campus)
        self.client.force_login(pastor)
        by_range = self.client.post("/approval-history/", {"start_date": "2026-12-01", "end_date": "2026-12-31"})
        self.assertEqual(by_range.status_code, 200)
        self.assertIn("Cargo Report 2026 - CW49-CW53 (2026-12-01 to 2026-12-31).xlsx", by_range["Content-Disposition"])
        by_week = self.client.post("/approval-history/", {"week": "Week 1"})
        self.assertIn(" - CW1.xlsx", by_week["Content-Disposition"])



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_80.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
