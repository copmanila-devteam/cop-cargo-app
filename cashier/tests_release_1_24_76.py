"""Release 1.24.76: actions on a record follow the same campus limits as the lists."""
import json
import re
from datetime import date
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus, Cashier
from cashier.release_notes_data import RELEASES
from cashier.views import may_act_on_campus


class CampusLimitTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.main, _ = Campus.objects.get_or_create(pk=1, defaults={"name": "Campus Main"})
        cls.north = Campus.objects.create(name="Campus North")
        cls.south = Campus.objects.create(name="Campus South")
        cls.south_leader = cls.person("south-leader", "LE", cls.south)
        cls.trip = Cashier.objects.create(leader=cls.south_leader, campus=cls.south, date=date(2026, 12, 20))

    @staticmethod
    def person(name, role, campus):
        return get_user_model().objects.create_user(email=f"{name}@example.test", password="Campus-test-Passw0rd!", type=role, campus=campus)

    def post(self, user, url_name, record_id):
        self.client.force_login(user)
        body = {"remarks": "Checked", "amount_released": 100, "voucher_code": "X"}
        return self.client.post(reverse(url_name, args=[record_id]), json.dumps(body), content_type="application/json")

    def test_a_pastor_of_another_campus_is_refused(self):
        pastor = self.person("north-pastor", "PTR", self.north)
        for url_name, record_id in (("approve_leader", self.south_leader.id), ("cashier_attendees", self.trip.id)):
            self.client.force_login(pastor)
            answer = self.client.get(reverse(url_name, args=[record_id])) if url_name == "cashier_attendees" else self.post(pastor, url_name, record_id)
            self.assertIn(answer.status_code, (403, 404), url_name)
        self.south_leader.refresh_from_db()
        self.assertFalse(self.south_leader.is_active_leader)

    def test_the_own_campus_pastor_still_can(self):
        pastor = self.person("south-pastor", "PTR", self.south)
        self.assertEqual(self.post(pastor, "approve_leader", self.south_leader.id).status_code, 200)

    def test_finance_amounts_and_remarks_follow_the_campus(self):
        north_finance = self.person("north-finance", "FI", self.north)
        for url_name in ("update-amount", "update-remarks"):
            self.assertEqual(self.post(north_finance, url_name, self.trip.id).status_code, 403, url_name)
        self.assertEqual(self.post(self.person("main-finance", "FI", self.main), "update-remarks", self.trip.id).status_code, 200)
        self.assertEqual(self.post(self.person("north-accountant", "ACNT", self.north), "update-remarks", self.trip.id).status_code, 403)  # view only since 1.24.97

    def test_a_leader_cannot_rewrite_remarks(self):
        self.assertEqual(self.post(self.south_leader, "update-remarks", self.trip.id).status_code, 403)

    def test_a_main_campus_pastor_stays_on_their_own_campus(self):
        self.assertFalse(may_act_on_campus(self.person("main-pastor", "PTR", self.main), self.south.id))



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_77.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
