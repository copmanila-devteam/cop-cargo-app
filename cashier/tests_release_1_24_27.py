"""Release 1.24.27: people list in User permissions with a right side panel for details and the user matrix."""
import json
import re
from datetime import date
from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.utils import timezone

from Account.models import UserType
from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
SOURCE_FOLDER = FRONTEND_FOLDER / "src"
PASSWORD = "correct-horse-battery"
PERMISSIONS_URL = "/reports/api/permissions/"


def source_of(relative_path):
    return (SOURCE_FOLDER / relative_path).read_text(encoding="utf-8")


class PeopleDetailsApiTests(TestCase):
    def setUp(self):
        self.campus = Campus.objects.create(name="Campus North")
        self.system_admin = UserType.objects.create_superuser(email="admin@example.org", password=PASSWORD, type="ADMIN", first_name="Ana", last_name="Cruz", campus=self.campus)
        self.leader = UserType.objects.create_user(email="leader@example.org", password=PASSWORD, type="LE", first_name="Paul", last_name="Reyes", campus=self.campus,
                                                   go_group_id=4321, is_active_leader=True, date_approved=date(2026, 3, 9))
        self.cashier = UserType.objects.create_user(email="cashier@example.org", password=PASSWORD, type="FI", campus=self.campus, is_active=False)
        self.client.force_login(self.system_admin)
        self.client.post("/reports/api/reauth/", json.dumps({"password": PASSWORD}), content_type="application/json")

    def people_by_email(self):
        response = self.client.get(PERMISSIONS_URL)
        self.assertEqual(response.status_code, 200)
        return {person["email"]: person for person in response.json()["people"]}

    def test_each_person_carries_account_details(self):
        leader = self.people_by_email()["leader@example.org"]
        self.assertEqual(leader["details"], {
            "first_name": "Paul", "last_name": "Reyes", "role_name": self.leader.get_type_display(), "is_active": True, "is_active_leader": True,
            "is_system_admin": False, "go_group_id": 4321, "date_joined": timezone.localtime(self.leader.date_joined).strftime("%Y-%m-%d"),
            "date_approved": "2026-03-09", "last_sign_in": "", "decision": None,  # decision added in 1.24.43
        })

    def test_missing_facts_are_empty_not_errors(self):
        people = self.people_by_email()
        cashier = people["cashier@example.org"]["details"]
        self.assertEqual((cashier["first_name"], cashier["last_name"], cashier["date_approved"], cashier["last_sign_in"], cashier["is_active"]), ("", "", "", "", False))
        self.assertTrue(people["admin@example.org"]["details"]["is_system_admin"])

    def test_last_sign_in_shows_once_the_person_has_signed_in(self):
        self.leader.last_login = timezone.now()
        self.leader.save(update_fields=["last_login"])
        self.assertEqual(self.people_by_email()["leader@example.org"]["details"]["last_sign_in"], timezone.localtime(self.leader.last_login).strftime("%Y-%m-%d %H:%M"))

    def test_details_stay_closed_to_people_who_cannot_manage_users(self):
        self.client.force_login(self.leader)
        self.assertIn(self.client.get(PERMISSIONS_URL).status_code, (401, 403))

    def test_the_older_person_fields_are_still_there(self):
        leader = self.people_by_email()["leader@example.org"]
        self.assertEqual((leader["name"], leader["role"], leader["campus"], leader["changes"]), ("Paul Reyes", "LE", "Campus North", {}))
        self.assertIn("effective", leader)


class ReportsAppTests(TestCase):
    def test_user_permissions_page_lists_people_and_opens_the_side_panel(self):
        panel = source_of("components/PermissionsPanel.tsx")
        for expected in ("<h2>People</h2>", "peopleMatching(matrix.people, personSearch)", "<PersonPanel person={person}", "aria-label={`Expand ${listedPerson.name}`}"):
            self.assertIn(expected, panel)
        self.assertNotIn("Permissions for one person", panel)

    def test_side_panel_is_a_labelled_dialog_that_expands_and_closes(self):
        side_panel = source_of("components/PersonPanel.tsx")
        for expected in ('role="dialog" aria-modal="true"', "aria-pressed={isExpanded}", "event.key === 'Escape'", "<h4>User matrix</h4>", "<h4>Account details</h4>", "Edit account details"):  # edits on the page since 1.24.44
            self.assertIn(expected, side_panel)
        self.assertIn(".side-panel.wide{width:min(960px,100%)}", source_of("styles.css"))


class VersionMilestoneTests(TestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_28.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = source_of("data/releases.ts")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
