"""Release 1.24.47: Teams alert send times."""
import datetime
import json
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import make_user
from ops_reports import alert_feed
from ops_reports.models import TeamsAlertSetting
from ops_reports.teams_alerts import SendResult, clean_send_times

FRONTEND_SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"
WEBHOOK = "https://example.webhook.office.com/webhookb2/abc"
ALERT = {"id": "issues:open", "category": "issues", "campus": "", "count": 1, "level": "bad", "title": "1 reported issue still open", "detail": "", "link": "/reports/issues/"}


def local_moment(hour, minute):
    return timezone.localtime().replace(hour=hour, minute=minute, second=0, microsecond=0)


class CleanSendTimesTests(SimpleTestCase):
    def test_times_are_sorted_padded_and_deduplicated(self):
        self.assertEqual(clean_send_times("17:30, 8:00 08:00"), ["08:00", "17:30"])
        self.assertEqual(clean_send_times(["12:00"]), ["12:00"])
        self.assertEqual(clean_send_times(""), [])

    def test_a_wrong_time_is_refused_in_plain_words(self):
        for wrong in ("25:00", "8am", "08:60", "0800"):
            with self.assertRaisesMessage(ValidationError, "is not a time"):
                clean_send_times(wrong)


class SendTimeIsDueTests(TestCase):
    def setUp(self):
        self.teams = TeamsAlertSetting.current()

    def test_no_send_times_means_every_check_may_post(self):
        self.assertTrue(alert_feed.teams_send_time_is_due(self.teams, local_moment(3, 0)))

    def test_only_the_first_check_after_each_time_may_post(self):
        self.teams.send_times = "08:00,12:00"
        self.teams.save()
        self.assertFalse(alert_feed.teams_send_time_is_due(self.teams, local_moment(7, 59)))
        self.assertTrue(alert_feed.teams_send_time_is_due(self.teams, local_moment(8, 2)))
        self.assertFalse(alert_feed.teams_send_time_is_due(self.teams, local_moment(8, 7)))
        self.assertFalse(alert_feed.teams_send_time_is_due(self.teams, local_moment(11, 59)))
        self.assertTrue(alert_feed.teams_send_time_is_due(self.teams, local_moment(12, 0)))
        self.assertTrue(alert_feed.teams_send_time_is_due(self.teams, local_moment(8, 1) + datetime.timedelta(days=1)))


class DeliverAtSendTimesTests(TestCase):
    def setUp(self):
        self.teams = TeamsAlertSetting.current()
        self.teams.is_enabled, self.teams.webhook_url, self.teams.minimum_level, self.teams.send_times = True, WEBHOOK, "info", "08:00"
        self.teams.save()

    def deliver_at(self, hour, minute, alerts):
        with mock.patch.object(alert_feed.timezone, "now", return_value=local_moment(hour, minute)), \
                mock.patch.object(alert_feed, "post_to_teams", return_value=SendResult(True, "Sent")) as post:
            sent = alert_feed.deliver_alerts(alerts=alerts, today=timezone.localdate())
        return sent["teams"], post.call_count

    def test_nothing_is_posted_between_send_times(self):
        self.assertEqual(self.deliver_at(7, 30, [ALERT]), (0, 0))
        self.assertEqual(self.deliver_at(8, 3, [ALERT]), (1, 1))

    def test_a_quiet_send_time_is_not_made_up_for_later(self):
        self.assertEqual(self.deliver_at(8, 3, []), (0, 0))
        self.assertEqual(self.deliver_at(9, 15, [ALERT]), (0, 0))


class SendTimesSettingsTests(TestCase):
    def setUp(self):
        self.client.force_login(make_user("admin@example.org", "ADMIN", is_superuser=True))

    def save(self, **changes):
        return self.client.post("/reports/api/alerts/teams/", data=json.dumps(changes), content_type="application/json")

    def test_send_times_are_saved_and_sent_back_as_a_list(self):
        response = self.save(send_times="17:00, 8:00")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["send_times"], ["08:00", "17:00"])
        self.assertEqual(TeamsAlertSetting.current().send_times, "08:00,17:00")

    def test_a_wrong_time_is_refused_and_nothing_changes(self):
        response = self.save(send_times="8am")
        self.assertEqual(response.status_code, 400)
        self.assertIn("is not a time", response.json()["error"])
        self.assertEqual(TeamsAlertSetting.current().send_times, "")

    def test_settings_panel_has_the_send_times_box(self):
        panel = (FRONTEND_SOURCE / "components" / "TeamsAlertsPanel.tsx").read_text(encoding="utf-8")
        self.assertIn("Send times (24-hour, split by commas)", panel)
        self.assertIn("send_times: sendTimesInput", panel)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_48.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
