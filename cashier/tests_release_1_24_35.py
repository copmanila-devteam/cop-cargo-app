"""Release 1.24.35: an upcoming Special Event shows on the Service Schedule before its day."""
import re
from datetime import date, time
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus, Event, ServiceSchedule
from cashier.release_notes_data import RELEASES

MONDAY = date(2026, 12, 21)


class UpcomingEventScheduleTests(TestCase):
    def setUp(self):
        self.main, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.north = Campus.objects.create(name="Campus North")
        leader = get_user_model().objects.create_user(email="leader@example.org", password="correct-horse-battery", type="LE", campus=self.main, is_active_leader=True)
        self.client.force_login(leader)
        self.thursday = ServiceSchedule.objects.create(campus=self.main, days="THU", time=time(15, 0))
        self.sunday = ServiceSchedule.objects.create(campus=self.main, days="SUN", time=time(10, 0))

    def schedules(self, campus=None):
        with patch("cashier.views.timezone.localdate", return_value=MONDAY):
            return self.client.get(reverse("get_schedules"), {"campus_id": (campus or self.main).pk}).json()

    def test_event_on_thursday_shows_on_monday(self):
        Event.objects.create(name="Worthy Candlelight Communion", start_date=date(2026, 12, 24))
        rows = {row["id"]: row for row in self.schedules()}
        self.assertTrue(rows[self.thursday.id]["is_special"])
        self.assertTrue(rows[self.thursday.id]["name"].startswith("Special Event: Worthy Candlelight Communion | "))
        self.assertEqual(rows[self.thursday.id]["date"], "2026-12-24")
        self.assertFalse(rows[self.sunday.id]["is_special"])

    def test_event_for_another_campus_does_not_show(self):
        Event.objects.create(name="North Night", start_date=date(2026, 12, 24), campus=self.north)
        self.assertFalse(any(row["is_special"] for row in self.schedules()))

    def test_multi_day_event_marks_every_service_in_its_dates_and_keeps_an_existing_prefix(self):
        Event.objects.create(name="Special Event: Christmas Weekend", start_date=date(2026, 12, 24), end_date=date(2026, 12, 27))
        names = [row["name"] for row in self.schedules()]
        self.assertTrue(all(name.startswith("Special Event: Christmas Weekend | ") for name in names), names)

    def test_order_stays_chronological_from_today(self):
        self.assertEqual([row["id"] for row in self.schedules()], [self.thursday.id, self.sunday.id])


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_36.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
