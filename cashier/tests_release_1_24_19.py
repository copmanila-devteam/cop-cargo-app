"""Release 1.24.19: saved members are shown in the CarGO Members card of the Trip page; tick to add them to the trip."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Attendees, Campus, LeadersAttendees
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"


class MembersInTheTripCardTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.leader = get_user_model().objects.create_user(email="leader@example.org", password="correct-horse", type="LE", campus=campus, is_active_leader=True)
        other_leader = get_user_model().objects.create_user(email="other@example.org", password="correct-horse", type="LE", campus=campus, is_active_leader=True)
        for owner, first_name, cop_id in ((self.leader, "Ana", 100001), (self.leader, "Ben", None), (other_leader, "Not Mine", 100009)):
            member = Attendees.objects.create(first_name=first_name, last_name="Cruz", cop_id=cop_id)
            LeadersAttendees.objects.create(attendee=member, leader=owner)
        self.client.force_login(self.leader)
        self.page = self.client.get(reverse("cashier_entry")).content.decode()

    def test_page_sends_only_this_leaders_saved_members(self):
        members = json.loads(re.search(r'<script id="attendees-data" type="application/json">(.*?)</script>', self.page, re.S).group(1))
        self.assertEqual([(member["first_name"], member["cop_id"]) for member in members], [("Ana", 100001), ("Ben", None)])

    def test_card_has_the_tick_list_and_the_two_buttons(self):
        card = self.page[self.page.index("CarGO Members (appears first on mobile)"):self.page.index("Trip Details (appears second on mobile")]
        for expected in ("Select Members Who Will Join", "In this trip", 'data-passengers-target="pickerList"', 'data-passengers-target="pickerSummary"',
                         'data-passengers-target="pickerSearch"', 'data-passengers-target="pickerEmpty"', 'id="manifest-list"', "Members Count",
                         'data-bs-target="#trip-invite-modal">Invite Members</button>', 'data-bs-target="#new-member-modal">Add Members</button>'):  # windows on the page since 1.24.34
            self.assertIn(expected, card)
        self.assertNotIn('data-bs-target="#passengerModal"', card)
        self.assertLess(card.index('data-passengers-target="pickerList"'), card.index('id="manifest-list"'))

    def test_ticks_add_and_remove_trip_members_and_follow_the_trip_list(self):
        for expected in ("pickerListTargetConnected() {", "toggleMember(tickBox) {", "this.renderPassengerCard(member.firstName, member.middleName, member.lastName, member.copId);",
                         "tripCard.remove();", "this.syncMemberPicker();", "memberName.textContent =", "filterMembers() {"):
            self.assertIn(expected, self.page)
        # The count and the submit button are still driven by the trip cards, so a tick is counted as soon as it adds one.
        self.assertIn("const count = document.querySelectorAll('.passenger-card').length;", self.page)

    def test_member_names_are_escaped_in_the_trip_list(self):
        self.assertIn("${this.escapeText(first)} ${this.escapeText(middle)} ${this.escapeText(last)}", self.page)
        self.assertNotIn('passenger-name">${first}', self.page)

    def test_invite_members_lands_on_the_invite_card(self):
        members_page = self.client.get(reverse("manage-attendees")).content.decode()
        self.assertEqual(members_page.count('id="invite"'), 1)
        self.assertLess(members_page.index('id="invite"'), members_page.index("Invite your Go Group Members"))

    def test_menu_calls_the_page_cargo_members(self):
        self.assertIn('<span class="leader-nav-label">CarGO Members</span>', self.page)
        self.assertNotIn("Manage Members", self.page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_20.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
