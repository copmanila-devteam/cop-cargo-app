"""Release 1.24.39: a member keeps a mobile number and email."""
import json
import re
from importlib import import_module
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from cashier.models import Attendees, Campus, InviteClaim, LeaderInvite, LeadersAttendees
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


class MemberContactDetailsTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.leader = get_user_model().objects.create_user(email="leader@example.org", password="correct-horse-battery", type="LE", campus=campus, is_active_leader=True)
        self.client.force_login(self.leader)

    def add_member(self, **fields):
        member = {"cop_id": "", "first_name": "Ana", "middle_name": "", "last_name": "Cruz", **fields}
        return self.client.post("/attendees/", data=json.dumps(member), content_type="application/json", **AJAX).json()

    def test_mobile_and_email_are_saved_and_listed(self):
        self.assertEqual(self.add_member(mobile=" 09171234567 ", email="ana@example.org")["Status"], "Success")
        member = Attendees.objects.get(first_name="Ana")
        self.assertEqual((member.mobile, member.email), ("09171234567", "ana@example.org"))
        listed = self.client.get("/attendees/", **AJAX).json()["data_entries"][0]
        self.assertEqual((listed["mobile"], listed["email"]), ("09171234567", "ana@example.org"))

    def test_both_stay_optional_and_old_requests_without_them_still_work(self):
        response = self.client.post("/attendees/", data=json.dumps({"cop_id": "", "first_name": "Ben", "middle_name": "", "last_name": "Reyes"}), content_type="application/json", **AJAX).json()
        self.assertEqual(response["Status"], "Success")
        self.assertEqual(Attendees.objects.get(first_name="Ben").mobile, "")

    def test_a_wrong_email_is_refused(self):
        response = self.add_member(email="not-an-email")
        self.assertEqual(response["Status"], "Error Fields")
        self.assertIn("email", response["message"])
        self.assertFalse(Attendees.objects.exists())

    def test_old_approved_sign_ups_are_copied_by_the_migration(self):
        member = Attendees.objects.create(first_name="Carla", last_name="Santos")
        LeadersAttendees.objects.create(leader=self.leader, attendee=member)
        invite = LeaderInvite.objects.create(leader=self.leader)
        InviteClaim.objects.create(invite=invite, first_name="Carla", last_name="Santos", mobile="09179998888", email="carla@example.org", attendee=member, status=InviteClaim.Status.SELECTED)
        import_module("cashier.migrations.0008_attendee_contact_details").copy_contact_details_from_sign_ups(apps, None)
        member.refresh_from_db()
        self.assertEqual((member.mobile, member.email), ("09179998888", "carla@example.org"))

    def test_members_page_shows_and_sends_both(self):
        page = self.client.get("/attendees/").content.decode()
        self.assertIn("<th>Mobile</th>", page)
        self.assertIn("<th>Email</th>", page)
        self.assertIn('data-attendees-target="emailerrors"', page)
        script = (PROJECT_ROOT / "static" / "js" / "attendees.js").read_text(encoding="utf-8")
        self.assertIn("mobile: form.elements.mobile.value", script)
        self.assertIn("email: form.elements.email.value", script)
        self.assertIn("{data: 'mobile'", script)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_40.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
