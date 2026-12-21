"""Release 1.24.34: Trip page members buttons work in place, required marks, glow and scroll on required fields."""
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
PASSWORD = "correct-horse-battery"
MARK = '<span class="required-mark" aria-hidden="true">*</span>'


class TripPageTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.leader = get_user_model().objects.create_user(email="leader@example.org", password=PASSWORD, type="LE", campus=campus, is_active_leader=True)
        self.client.force_login(self.leader)
        self.page = self.client.get("/trip", follow=True).content.decode()

    def test_both_buttons_open_windows_on_the_page(self):
        self.assertIn('data-bs-target="#trip-invite-modal">Invite Members</button>', self.page)
        self.assertIn('data-bs-target="#new-member-modal">Add Members</button>', self.page)
        self.assertIn(f'data-invite-url="{reverse("my-invite-link")}"', self.page)
        self.assertIn(f'data-save-url="{reverse("manage-attendees")}"', self.page)
        self.assertIn("js/trip-members.js", self.page)
        self.assertIn("js/vendor/qrcode-generator.js", self.page)
        self.assertNotIn(f'href="{reverse("manage-attendees")}#invite"', self.page)

    def test_add_member_window_has_the_members_page_fields_and_does_not_close_by_accident(self):
        window = self.page[self.page.index('id="new-member-modal"') - 80:self.page.index('id="new-member-save"')]
        self.assertIn('data-bs-backdrop="static" data-bs-keyboard="false"', window)
        for field_name in ("cop_id", "first_name", "middle_name", "last_name", "mobile", "email"):
            self.assertIn(f'name="{field_name}"', window, field_name)

    def test_required_marks_note_and_no_optional_on_plate(self):
        self.assertIn(f"Fields marked {MARK} are required.", self.page)
        self.assertIn(f"Select Members Who Will Join{MARK}</h3>", self.page)
        for label in ("Origin", "Campus", "Service Schedule", "Subsidy Type", "Vehicle Type", "Capacity", "Upload Receipts/Photos"):
            self.assertIn(f">{label}{MARK}</label>", self.page, label)
        self.assertIn('<label class="form-label">Plate Number</label>', self.page)
        self.assertNotIn("(Optional)</span></label>\n                                <input type=\"text\" name=\"plate_num\"", self.page)

    def test_required_fields_have_the_required_attribute_for_the_glow(self):
        for field_name in ("start_location", "campus", "service_schedule", "subsidy_type", "vehicle", "capacity"):
            tag_start = self.page.index(f'name="{field_name}"')
            tag = self.page[self.page.rfind("<", 0, tag_start):self.page.index(">", tag_start)]
            self.assertIn("required", tag, field_name)

    def test_the_address_used_by_add_members_saves_and_links_the_member(self):
        response = self.client.post(reverse("manage-attendees"), data=json.dumps({"cop_id": "", "first_name": "Ana", "middle_name": "", "last_name": "Cruz"}),
                                    content_type="application/json", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json()["Status"], "Success")
        self.assertTrue(LeadersAttendees.objects.filter(leader=self.leader, attendee__first_name="Ana", attendee__last_name="Cruz").exists())

    def test_invite_link_address_answers_with_a_link(self):
        answer = self.client.get(reverse("my-invite-link"), HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()
        self.assertTrue(answer["url"].startswith("http://testserver/invite/"))


class TripMembersScriptTests(SimpleTestCase):
    def test_script_posts_with_the_csrf_token_and_redraws_the_list(self):
        script = (PROJECT_ROOT / "static" / "js" / "trip-members.js").read_text(encoding="utf-8")
        for expected in ("'X-CSRFToken': csrfToken()", "sessionStorage.setItem(DRAFT_KEY", "memberForm.addEventListener('input', saveDraft);", "passengers.renderMemberPicker();", "passengers.renderPassengerCard(", "drawQrCode(qrCanvas, inviteUrl, 480, logo)"):
            self.assertIn(expected, script)

    def test_glow_and_scroll_target(self):
        css = (PROJECT_ROOT / "static" / "css" / "cargo_form.css").read_text(encoding="utf-8")
        self.assertIn(".cargo-combobox:has(select[required]:invalid) .cargo-combobox-input {", css)
        trip_page = (PROJECT_ROOT / "templates" / "cargo_form.html").read_text(encoding="utf-8")
        self.assertIn("closest('.cargo-combobox').querySelector('.cargo-combobox-input')", trip_page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_35.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
