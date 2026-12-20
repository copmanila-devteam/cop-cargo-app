"""Release 1.24.6: Trip History shows Arrival Time on two lines, Origin, Service Schedule, Voucher and a View button."""
import re
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from cashier.models import Campus, Cashier
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
TRIP_HISTORY_COLUMNS = ["Arrival Time", "Origin", "Service Schedule", "Voucher", "Trip"]


class TripHistoryRowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.leader = get_user_model().objects.create_user(
            email="leader@example.org", password="correct-horse", type="LE", campus=self.campus, is_active_leader=True)
        self.client.force_login(self.leader)

    def history_rows(self):
        response = self.client.get(reverse("booking-history"), HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        return response.json()["data_entries"]

    def test_row_carries_the_arrival_in_two_parts_and_a_link_to_the_trip(self):
        arrival = timezone.make_aware(datetime(2026, 12, 20, 9, 42))
        trip = Cashier.objects.create(leader=self.leader, campus=self.campus, date=arrival.date(), time_arrived=arrival)
        row = self.history_rows()[0]
        local_arrival = arrival.astimezone()
        self.assertEqual(row["arrival_date"], local_arrival.strftime("%b %d, %Y"))
        self.assertEqual(row["arrival_time"], local_arrival.strftime("%I:%M %p").lstrip("0"))
        self.assertEqual(row["arrival_sort_key"], local_arrival.strftime("%Y-%m-%dT%H:%M:%S"))
        self.assertEqual(row["confirmation_url"], reverse("trip-confirmation", args=[trip.pk]))
        self.assertEqual(row["voucher_code"], "")  # not released yet: the page shows "Unreleased"

    def test_page_lists_the_five_columns_in_order(self):
        page = self.client.get(reverse("booking-history")).content.decode()
        self.assertEqual(re.findall(r"<th>([^<]+)</th>", page), TRIP_HISTORY_COLUMNS)


class TripHistoryScriptTests(SimpleTestCase):
    def setUp(self):
        self.script = (PROJECT_ROOT / "static" / "js" / "history.js").read_text(encoding="utf-8")

    def test_columns_match_the_page_header(self):
        self.assertEqual(re.findall(r"\{ data: '(\w+)'", self.script), ["arrival_date", "origin", "service_schedule", "voucher_code", "confirmation_url"])

    def test_voucher_says_unreleased_until_it_has_a_code(self):
        self.assertIn(">Unreleased</span>", self.script)

    def test_values_are_escaped_before_they_reach_the_page(self):
        for cell in ("escapeHtml(booking.arrival_date)", "escapeHtml(voucherCode)", "escapeHtml(confirmationUrl)"):
            self.assertIn(cell, self.script)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_7.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
