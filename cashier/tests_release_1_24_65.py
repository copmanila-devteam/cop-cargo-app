"""Release 1.24.65: the Leader sees new invite sign-ups from any page."""
import re
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES


class LeaderSignUpBadgeTests(TestCase):
    def setUp(self):
        campus = Campus.objects.create(name="Badge Test Campus")
        leader = get_user_model().objects.create_user(
            email="badge-leader@example.test", password="Badge-test-Passw0rd!", type="LE", campus=campus,
            is_active_leader=True)
        self.client.force_login(leader)

    def test_trip_page_carries_the_badge_the_notice_and_the_checker(self):
        response = self.client.get(reverse("cashier_entry"))
        for expected in ('data-claims-url="%s"' % reverse("pending-claims"), "leader-nav-badge",
                         "data-claims-notice", "js/leader-claims-badge.js"):
            self.assertContains(response, expected)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_66.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
