"""Release 1.24.20: several people in one invite sign-up; new sign-ups reach the leader's page without a reload."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Attendees, Campus, InviteClaim, LeaderInvite, LeadersAttendees
from cashier.release_notes_data import RELEASES
from cashier.views import MAX_EXTRA_PEOPLE_PER_SIGN_UP, MAX_PENDING_CLAIMS_PER_INVITE

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
MAIN_PERSON = {"first_name": "Ana", "middle_name": "", "last_name": "Cruz", "mobile": "09171234567", "email": "ana@example.org", "cop_id": ""}


class SignUpSeveralPeopleTests(TestCase):
    def setUp(self):
        cache.clear()
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.leader = get_user_model().objects.create_user(email="leader@example.org", password="correct-horse", type="LE", campus=campus, is_active_leader=True, first_name="Grace", last_name="Lim")
        self.invite = LeaderInvite.objects.create(leader=self.leader, is_active=True)
        self.invite_url = reverse("invite", args=[self.invite.token])

    def sign_up(self, extra_people=None, **main_changes):
        form_data = {**MAIN_PERSON, **main_changes}
        if extra_people is not None:
            form_data["extra_people"] = extra_people if isinstance(extra_people, str) else json.dumps(extra_people)
        return self.client.post(self.invite_url, form_data)

    def waiting_names(self):
        return sorted(f"{claim.first_name} {claim.last_name}" for claim in InviteClaim.objects.filter(invite=self.invite))

    def test_one_person_still_signs_up_as_before(self):
        for extra_people in (None, [], "[]", ""):
            InviteClaim.objects.all().delete()
            response = self.sign_up(extra_people)
            self.assertContains(response, "Thank you!")
            self.assertEqual(self.waiting_names(), ["Ana Cruz"], repr(extra_people))

    def test_family_is_saved_with_the_same_mobile_and_email(self):
        response = self.sign_up([{"first_name": "Ben", "last_name": "Cruz"}, {"first_name": " Carla ", "middle_name": "S", "last_name": "Cruz", "cop_id": "100003"}])
        self.assertContains(response, "The details of <strong>Ana Cruz</strong> and 2 other people were")
        self.assertEqual(self.waiting_names(), ["Ana Cruz", "Ben Cruz", "Carla Cruz"])
        carla = InviteClaim.objects.get(first_name="Carla")
        self.assertEqual((carla.mobile, carla.email, carla.cop_id, carla.middle_name, carla.status), ("09171234567", "ana@example.org", 100003, "S", InviteClaim.Status.PENDING))

    def test_one_other_person_is_worded_in_the_singular(self):
        self.assertContains(self.sign_up([{"first_name": "Ben", "last_name": "Cruz"}]), "and 1 other person were")

    def test_a_problem_with_one_person_saves_nobody_and_says_who(self):
        problems = (
            ([{"first_name": "Ben", "last_name": ""}], "Person 2: Last name:"),
            ([{"first_name": "Ben", "last_name": "Cruz"}, {"first_name": "", "last_name": "Cruz"}], "Person 3: First name:"),
            ([{"first_name": "ana", "last_name": "CRUZ"}], "Person 2: this person is listed twice."),
            ([{"first_name": "Ben", "last_name": "Cruz", "cop_id": "5"}, {"first_name": "Dan", "last_name": "Cruz", "cop_id": "5"}], "Person 3: this person is listed twice."),
            ([{"first_name": "Ben", "last_name": "Cruz", "cop_id": "1234567"}], "Person 2: COP ID:"),
            ("{not json", "The other people could not be read."),
            ([["Ben", "Cruz"]], "The other people could not be read."),
        )
        for extra_people, expected_message in problems:
            response = self.sign_up(extra_people)
            self.assertContains(response, expected_message, msg_prefix=repr(extra_people))
            self.assertEqual(InviteClaim.objects.count(), 0, repr(extra_people))

    def test_people_typed_come_back_after_a_refusal(self):
        response = self.sign_up([{"first_name": "Ben", "last_name": ""}])
        hidden_value = re.search(r'name="extra_people" id="id_extra_people" value="([^"]*)"', response.content.decode()).group(1)
        self.assertIn("Ben", hidden_value)

    def test_someone_already_a_member_or_already_waiting_is_refused(self):
        LeadersAttendees.objects.create(attendee=Attendees.objects.create(first_name="Old", last_name="Member", cop_id=100009), leader=self.leader)
        self.assertContains(self.sign_up([{"first_name": "Old", "last_name": "Member", "cop_id": "100009"}]), "Person 2: You are already a member of this group.")
        self.assertEqual(InviteClaim.objects.count(), 0)
        InviteClaim.objects.create(invite=self.invite, first_name="Ben", last_name="Cruz", mobile="09171234567", email="ana@example.org")
        self.assertContains(self.sign_up([{"first_name": "Ben", "last_name": "Cruz"}]), "Person 2: This person has already been submitted.")
        self.assertEqual(InviteClaim.objects.count(), 1)

    def test_at_most_nine_other_people(self):
        too_many = [{"first_name": f"Person{number}", "last_name": "Cruz"} for number in range(MAX_EXTRA_PEOPLE_PER_SIGN_UP + 1)]
        self.assertContains(self.sign_up(too_many), f"at most {MAX_EXTRA_PEOPLE_PER_SIGN_UP} other people")
        self.assertEqual(InviteClaim.objects.count(), 0)
        self.assertContains(self.sign_up(too_many[:MAX_EXTRA_PEOPLE_PER_SIGN_UP]), "Thank you!")
        self.assertEqual(InviteClaim.objects.count(), MAX_EXTRA_PEOPLE_PER_SIGN_UP + 1)

    def test_a_group_with_a_full_waiting_list_refuses_the_family(self):
        InviteClaim.objects.bulk_create([InviteClaim(invite=self.invite, first_name=f"Waiting{number}", last_name="Person", mobile="09170000000", email="w@example.org")
                                         for number in range(MAX_PENDING_CLAIMS_PER_INVITE - 2)])
        response = self.sign_up([{"first_name": "Ben", "last_name": "Cruz"}, {"first_name": "Dan", "last_name": "Cruz"}])
        self.assertContains(response, "too many sign-ups waiting")
        self.assertEqual(InviteClaim.objects.count(), MAX_PENDING_CLAIMS_PER_INVITE - 2)

    def test_form_has_the_add_another_person_button(self):
        page = self.client.get(self.invite_url).content.decode()
        for expected in ('id="extra-people-add"', 'name="extra_people" id="id_extra_people" value="[]"', "Coming with family or friends?", "const MAX_EXTRA_PEOPLE = 9;"):
            self.assertIn(expected, page)
        self.assertEqual(MAX_EXTRA_PEOPLE_PER_SIGN_UP, 9)


class LiveSignUpQueueTests(SimpleTestCase):
    def setUp(self):
        self.page_script = (PROJECT_ROOT / "static" / "js" / "attendees.js").read_text(encoding="utf-8")

    def test_members_page_asks_for_waiting_sign_ups_while_it_is_open(self):
        for expected in ("this._startWatchingClaims()", "const CHECK_EVERY_MS = 20000;", "if (!document.hidden) this.loadClaims();", "clearInterval(this._claimsTimer);",
                         "document.addEventListener('visibilitychange', this._whenTabShown);", "document.removeEventListener('visibilitychange', this._whenTabShown);"):
            self.assertIn(expected, self.page_script)

    def test_list_is_redrawn_only_when_it_changed_and_a_new_sign_up_is_announced(self):
        self.assertIn("if (waitingNow === this._waitingClaimIds) return;", self.page_script)
        self.assertIn("A new person signed up through your invite link.", self.page_script)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_21.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
