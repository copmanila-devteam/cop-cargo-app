"""Release 1.24.44: edit on the page itself (accounts in User permissions, fares in Fare matrix)."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from cashier.models import Campus, City, Matrix, Vehicle
from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import make_user

FRONTEND_SOURCE = Path(settings.BASE_DIR) / "ops_reports" / "frontend" / "src"


def source_of(relative_path):
    return (FRONTEND_SOURCE / relative_path).read_text(encoding="utf-8")


class FaresSayWhoMayEditThemTests(TestCase):
    def setUp(self):
        self.pastor = make_user("pastor@example.org", "PTR")
        other_campus = Campus.objects.create(name="Campus North")
        city = City.objects.create(name="Pasig")
        vehicle = Vehicle.objects.create(name="Van", peso_price=0)
        self.other_fare = Matrix.objects.create(city=city, campus=self.pastor.campus, vehicle=vehicle, peso_price=120)
        self.own_fare = Matrix.objects.create(city=city, campus=other_campus, vehicle=vehicle, peso_price=150)
        # Campus Main may change every campus, so the pastor is moved to a branch campus
        self.pastor.campus = other_campus
        self.pastor.save()

    def fares_by_id(self, user):
        self.client.force_login(user)
        response = self.client.get("/reports/api/fares/")
        self.assertEqual(response.status_code, 200)
        return {fare["id"]: fare for fare in response.json()["fares"]}

    def test_each_fare_carries_its_id_and_an_own_campus_edit_flag(self):
        from ops_reports.models import UserPermission
        UserPermission.objects.create(user=self.pastor, permission="edit_fares", allowed=True)
        fares = self.fares_by_id(self.pastor)
        self.assertEqual(set(fares), {self.own_fare.pk, self.other_fare.pk})
        self.assertEqual((fares[self.own_fare.pk]["can_edit"], fares[self.other_fare.pk]["can_edit"]), (True, False))

    def test_view_only_people_may_edit_nothing(self):
        accountant = make_user("accountant@example.org", "ACNT")
        self.assertEqual({fare["can_edit"] for fare in self.fares_by_id(accountant).values()}, {False})


class EditOnThePageSourceTests(SimpleTestCase):
    def test_one_shared_form_is_used_by_all_three_pages(self):
        shared_form = source_of("components/RowForm.tsx")
        for exported in ("export function FieldInput(", "export function RowForm(", "export function useRowEditor("):
            self.assertIn(exported, shared_form)
        self.assertNotIn("function RowForm(", source_of("pages/ManageData.tsx"))
        self.assertIn("import { RowForm } from '../components/RowForm';", source_of("pages/ManageData.tsx"))

    def test_user_permissions_edits_the_account_without_leaving(self):
        panel = source_of("components/PermissionsPanel.tsx")
        self.assertIn("useRowEditor('users'", panel)
        self.assertIn("onEditAccount={() => accountEditor.open(person.id)}", panel)
        self.assertNotIn("go('manage')", panel)

    def test_fare_matrix_has_an_edit_button_per_fare(self):
        fares_page = source_of("pages/Fares.tsx")
        self.assertIn("useRowEditor('fares'", fares_page)
        self.assertIn("onClick={() => fareEditor.open(fare.id)}", fares_page)
        self.assertIn("Other campus", fares_page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_45.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
