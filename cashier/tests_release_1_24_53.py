"""Release 1.24.53: one checkbox hides every origin never used in a trip."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Cashier, City
from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import make_user
from ops_reports.models import AuditLog
from ops_reports.reauth import REAUTH_SESSION_KEY

FRONTEND_SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"
HIDE_URL = "/reports/api/manage/cities/hide-unused/"


class HideUnusedOriginsTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin@example.org", "ADMIN", is_superuser=True)
        leader = make_user("leader@example.org", "LE", is_active_leader=True)
        self.used = City.objects.create(name="Pasig")
        self.never_used = [City.objects.create(name=name) for name in ("Taguig", "Makati")]
        Cashier.objects.create(leader=leader, campus=leader.campus, start_location=self.used, date=timezone.localdate(), time_arrived=timezone.now())
        self.unlock(self.admin)

    def unlock(self, user):
        self.client.force_login(user)
        session = self.client.session
        session[REAUTH_SESSION_KEY] = timezone.now().timestamp()
        session.save()

    def set_hidden(self, hidden):
        return self.client.post(HIDE_URL, data=json.dumps({"hidden": hidden}), content_type="application/json")

    def hidden_names(self):
        return sorted(City.objects.filter(is_hidden=True).values_list("name", flat=True))

    def test_cities_list_counts_the_never_used_origins(self):
        summary = self.client.get("/reports/api/manage/cities/").json()["unused_origins"]
        self.assertEqual(summary, {"count": 2, "hidden": 0, "all_hidden": False})
        self.assertNotIn("unused_origins", self.client.get("/reports/api/manage/campuses/").json())

    def test_ticking_hides_only_never_used_origins_and_unticking_shows_them(self):
        response = self.set_hidden(True)
        self.assertEqual((response.status_code, response.json()["changed"], response.json()["unused_origins"]["all_hidden"]), (200, 2, True))
        self.assertEqual(self.hidden_names(), ["Makati", "Taguig"])
        self.assertEqual(self.set_hidden(False).json()["changed"], 2)
        self.assertEqual(self.hidden_names(), [])

    def test_a_used_origin_hidden_by_hand_stays_hidden(self):
        City.objects.filter(pk=self.used.pk).update(is_hidden=True)
        self.set_hidden(True)
        self.set_hidden(False)
        self.assertEqual(self.hidden_names(), ["Pasig"])

    def test_the_change_is_logged_once_and_a_wrong_body_is_refused(self):
        self.set_hidden(True)
        self.set_hidden(True)
        self.assertEqual(AuditLog.objects.filter(action="update_data", model="City", new_value__never_used_origins_hidden=True).count(), 1)
        self.assertEqual(self.client.post(HIDE_URL, data=json.dumps({"hidden": "yes"}), content_type="application/json").status_code, 400)

    def test_people_without_manage_data_are_refused(self):
        self.unlock(make_user("accountant@example.org", "ACNT"))
        self.assertEqual(self.set_hidden(True).status_code, 403)
        self.assertEqual(self.hidden_names(), [])

    def test_cities_list_shows_the_checkbox(self):
        page = (FRONTEND_SOURCE / "pages" / "ManageData.tsx").read_text(encoding="utf-8")
        self.assertIn('type="checkbox" checked={unusedOrigins.all_hidden}', page)
        self.assertIn("never used in a trip from the dropdowns", page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_54.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
