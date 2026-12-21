"""Release 1.24.51: change a member's mobile number and email."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.models import Attendees, LeadersAttendees
from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import AuditCaptureTestCase, entries, make_user

PROJECT_ROOT = Path(settings.BASE_DIR)


class EditMemberContactTests(AuditCaptureTestCase):
    def setUp(self):
        super().setUp()
        self.member = Attendees.objects.create(first_name="Ana", last_name="Cruz")
        LeadersAttendees.objects.create(attendee=self.member, leader=self.leader)
        self.client.force_login(self.leader)

    def change(self, member_id=None, **details):
        return self.client.patch(f"/attendees/{member_id or self.member.id}/contact/", data=json.dumps(details), content_type="application/json")

    def test_mobile_and_email_are_changed_and_logged_without_their_values(self):
        response = self.change(mobile=" 09171234567 ", email="ana@example.org")
        self.assertEqual(response.status_code, 200, response.content)
        self.member.refresh_from_db()
        self.assertEqual((self.member.mobile, self.member.email), ("09171234567", "ana@example.org"))
        entry = entries("update_member_contact")[0]
        self.assertEqual((entry.actor, entry.new_value["changed"]), (self.leader, ["mobile", "email"]))
        self.assertNotIn("09171234567", json.dumps(entry.new_value))

    def test_both_can_be_cleared(self):
        self.change(mobile="09171234567", email="ana@example.org")
        self.assertEqual(self.change(mobile="", email="").status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual((self.member.mobile, self.member.email), ("", ""))

    def test_a_wrong_email_is_refused(self):
        response = self.change(mobile="", email="not-an-email")
        self.assertEqual(response.status_code, 400)
        self.member.refresh_from_db()
        self.assertEqual(self.member.email, "")

    def test_another_leaders_member_cannot_be_changed(self):
        other_leader = make_user("other@example.org", "LE", is_active_leader=True)
        other_member = Attendees.objects.create(first_name="Ben", last_name="Reyes")
        LeadersAttendees.objects.create(attendee=other_member, leader=other_leader)
        self.assertEqual(self.change(member_id=other_member.id, mobile="09170000000").status_code, 404)
        other_member.refresh_from_db()
        self.assertEqual(other_member.mobile, "")

    def test_saving_the_same_details_adds_no_audit_entry(self):
        self.change(mobile="09171234567")
        self.change(mobile="09171234567")
        self.assertEqual(len(entries("update_member_contact")), 1)

    def test_members_page_has_the_edit_button_and_window(self):
        page = self.client.get("/attendees/").content.decode()
        self.assertIn('id="editContactModal"', page)
        self.assertIn('data-action="submit->attendees#saveContact"', page)
        script = (PROJECT_ROOT / "static" / "js" / "attendees.js").read_text(encoding="utf-8")
        self.assertIn('data-action="click->attendees#openContactEditor"', script)
        self.assertIn("method: 'PATCH'", script)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_52.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
