"""Release 1.24.66: the portal APIs on System health."""
import re
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports import api_checks


class ApiHealthRowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        campus = Campus.objects.create(name="Api Test Campus")
        for role_type in ("LE", "PTR", "FI"):
            get_user_model().objects.create_user(
                email=f"api-{role_type.lower()}@example.test", password="Api-test-Passw0rd!", type=role_type,
                campus=campus, is_active_leader=True)

    def rows(self):
        return {row["check"]: row for row in api_checks.api_health_rows()}

    def test_every_api_answers_the_role_it_is_for(self):
        rows = self.rows()
        self.assertEqual(len(rows), 5)
        for row in rows.values():
            self.assertEqual(row["status"], "ok", row["detail"])
        self.assertIn("Leader: not this account\'s API", rows["API: Pending approvals"]["detail"])
        self.assertIn("Pastor: JSON OK", rows["API: Pending approvals"]["detail"])
        self.assertIn("Cashier: JSON OK", rows["API: Approved bookings"]["detail"])

    def test_checking_signs_nobody_in(self):
        api_checks.api_health_rows()
        self.assertFalse(get_user_model().objects.filter(last_login__isnull=False).exists())

    def test_a_broken_api_is_a_problem(self):
        with mock.patch("cashier.views.PastorApprovals.get", side_effect=RuntimeError("broken")):
            self.assertEqual(self.rows()["API: Pending approvals"]["status"], "fail")



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        self.assertGreaterEqual(tuple(map(int, settings.APP_VERSION.split("."))), (1, 24, 66))  # compare as numbers, not text
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
