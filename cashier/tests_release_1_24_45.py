"""Release 1.24.45: deleting an account asks for its email (type to confirm), then the password."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Campus, Cashier
from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import make_user
from ops_reports.reauth import REAUTH_SESSION_KEY

FRONTEND_SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"
PASSWORD = "correct-horse"


class TypeTheEmailToDeleteTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin@example.org", "ADMIN", is_superuser=True)
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True)
        Cashier.objects.create(leader=self.leader, campus=self.leader.campus, date=timezone.localdate(), time_arrived=timezone.now())
        self.client.force_login(self.admin)
        session = self.client.session
        session[REAUTH_SESSION_KEY] = timezone.now().timestamp()
        session.save()
        self.url = f"/reports/api/manage/users/{self.leader.pk}/"

    def delete(self, **body):
        return self.client.delete(self.url, data=json.dumps({"password": PASSWORD, **body}), content_type="application/json")

    def plan(self):
        return self.client.get(self.url + "delete-preview/").json()

    def test_plan_names_the_email_to_type_and_the_trips_that_go(self):
        plan = self.plan()
        self.assertEqual((plan["confirm_text"], plan["can_delete"]), ("leader@example.org", True))
        self.assertGreaterEqual(plan["related_total"], 1)

    def test_nothing_is_deleted_without_the_email_or_with_a_wrong_one(self):
        related_total = self.plan()["related_total"]
        for typed in (None, "", "other@example.org"):
            body = {"confirmed_related": related_total, **({} if typed is None else {"confirm_text": typed})}
            response = self.delete(**body)
            self.assertEqual(response.status_code, 400, typed)
            self.assertIn("Type leader@example.org exactly", response.json()["error"])
        self.assertTrue(get_user_model().objects.filter(pk=self.leader.pk).exists())

    def test_the_right_email_and_password_delete_the_account(self):
        response = self.delete(confirmed_related=self.plan()["related_total"], confirm_text=" Leader@Example.org ")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(get_user_model().objects.filter(pk=self.leader.pk).exists())

    def test_other_lists_need_no_typed_text(self):
        campus = Campus.objects.create(name="Campus Spare")
        self.assertEqual(self.client.get(f"/reports/api/manage/campuses/{campus.pk}/delete-preview/").json()["confirm_text"], "")
        response = self.client.delete(f"/reports/api/manage/campuses/{campus.pk}/", data=json.dumps({"password": PASSWORD}), content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)

    def test_delete_window_keeps_the_button_off_until_the_email_matches(self):
        page = (FRONTEND_SOURCE / "components" / "DeleteDialog.tsx").read_text(encoding="utf-8")  # moved in 1.24.52
        self.assertIn("disabled={isDeleting || !password || !hasTypedConfirmText}", page)
        self.assertIn("typedConfirmText.trim().toLowerCase() === textToType.toLowerCase()", page)
        self.assertIn("deleteManageRow(table.key, row.id, password, plan.related_total, typedConfirmText)", page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_46.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
