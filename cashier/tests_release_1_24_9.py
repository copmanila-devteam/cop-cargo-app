"""Release 1.24.9: alerts can be marked as read, per person."""
import json
import re
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Campus, Cashier
from cashier.release_notes_data import RELEASES
from ops_reports.alert_feed import MAX_KEY_LENGTH, READ_CHANNEL, mark_alerts_read, read_alert_keys
from ops_reports.models import AlertDelivery

PROJECT_ROOT = Path(settings.BASE_DIR)
FEED_URL = "/reports/api/alerts/feed/"
READ_URL = "/reports/api/alerts/read/"


def make_user(email, user_type):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus)


class MarkAlertsReadTests(TestCase):
    def setUp(self):
        cache.clear()
        self.pastor = make_user("pastor@example.org", "PTR")
        leader = make_user("leader@example.org", "LE")
        get_user_model().objects.filter(pk=leader.pk).update(is_active_leader=True)  # approved, so only the trip raises an alert
        today = timezone.localdate()
        Cashier.objects.create(leader=leader, campus=self.pastor.campus, date=today,
                               time_arrived=timezone.make_aware(datetime(today.year, today.month, today.day, 9, 40)))
        self.client.force_login(self.pastor)

    def post_keys(self, keys):
        return self.client.post(READ_URL, json.dumps({"keys": keys}), content_type="application/json")

    def test_feed_gives_each_alert_a_key_and_starts_unread(self):
        feed = self.client.get(FEED_URL).json()
        self.assertEqual(len(feed["alerts"]), 1)
        self.assertTrue(feed["alerts"][0]["key"].endswith(":trip_approvals:Main:1"))
        self.assertEqual(feed["read_keys"], [])

    def test_marking_is_kept_for_that_person_only(self):
        key = self.client.get(FEED_URL).json()["alerts"][0]["key"]
        self.assertEqual(self.post_keys([key]).json()["read_keys"], [key])
        self.assertEqual(self.client.get(FEED_URL).json()["read_keys"], [key])
        self.client.force_login(make_user("pastor2@example.org", "PTR"))
        self.assertEqual(self.client.get(FEED_URL).json()["read_keys"], [])

    def test_marking_twice_is_harmless_and_a_changed_alert_is_new_again(self):
        key = self.client.get(FEED_URL).json()["alerts"][0]["key"]
        self.post_keys([key, key])
        self.assertEqual(self.post_keys([key]).status_code, 200)
        self.assertEqual(AlertDelivery.objects.filter(channel=READ_CHANNEL).count(), 1)
        leader = get_user_model().objects.get(email="leader@example.org")
        Cashier.objects.create(leader=leader, campus=self.pastor.campus, date=timezone.localdate())
        new_key = self.client.get(FEED_URL).json()["alerts"][0]["key"]
        self.assertNotEqual(new_key, key)  # two bookings wait now, so it shows as unread again

    def test_unusable_requests_are_refused_or_skipped(self):
        self.assertEqual(self.client.post(READ_URL, "not json", content_type="application/json").status_code, 400)
        self.assertEqual(self.client.post(READ_URL, json.dumps({"keys": "one"}), content_type="application/json").status_code, 400)
        self.assertEqual(mark_alerts_read(self.pastor, ["", 5, None, "x" * (MAX_KEY_LENGTH + 1), "kept"]), 1)
        self.assertEqual(read_alert_keys(self.pastor), ["kept"])
        self.assertEqual(self.client.get(READ_URL).status_code, 405)

    def test_leaders_and_signed_out_people_cannot_mark(self):
        self.client.force_login(get_user_model().objects.get(email="leader@example.org"))
        self.assertEqual(self.post_keys(["a"]).status_code, 403)
        self.client.logout()
        self.assertEqual(self.post_keys(["a"]).status_code, 302)

    def test_read_marks_do_not_count_as_sent_emails(self):
        self.post_keys(["today:trip_approvals:Main:1"])
        self.assertFalse(AlertDelivery.objects.exclude(channel=READ_CHANNEL).exists())


class AlertsPageSourceTests(SimpleTestCase):
    def test_page_offers_mark_as_read_and_an_unread_filter(self):
        page = (PROJECT_ROOT / "ops_reports" / "frontend" / "src" / "pages" / "Alerts.tsx").read_text(encoding="utf-8")
        for expected in ("Mark all as read", "Mark as read", "Unread ({unreadKeys.length})", "markAlertsAsRead"):
            self.assertIn(expected, page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_10.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
