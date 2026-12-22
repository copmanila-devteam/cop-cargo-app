"""Release 1.24.75: each added person on an invite sign-up has their own optional mobile and email."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus, InviteClaim, LeaderInvite
from cashier.release_notes_data import RELEASES

SIGNER = {"first_name": "Ana", "middle_name": "", "last_name": "Cruz", "mobile": "09171234567", "email": "ana@example.test", "cop_id": ""}


class AddedPeopleContactTests(TestCase):
    def setUp(self):
        cache.clear()
        campus, _ = Campus.objects.get_or_create(pk=1, defaults={"name": "Campus Main"})
        leader = get_user_model().objects.create_user(email="contact-leader@example.test", password="Invite-test-Passw0rd!", type="LE",
                                                      campus=campus, is_active_leader=True)
        self.invite = LeaderInvite.objects.create(leader=leader, is_active=True)

    def sign_up(self, people):
        return self.client.post(reverse("invite", args=[self.invite.token]), {**SIGNER, "extra_people": json.dumps(people)})

    def test_each_person_keeps_their_own_contact_details(self):
        response = self.sign_up([{"first_name": "Ben", "last_name": "Cruz", "mobile": "0918 765-4321", "email": "ben@example.test"},
                                 {"first_name": "Carla", "last_name": "Cruz"}])
        self.assertContains(response, "Thank you!")
        saved = dict((claim.first_name, (claim.mobile, claim.email)) for claim in InviteClaim.objects.all())
        self.assertEqual(saved, {"Ana": ("09171234567", "ana@example.test"), "Ben": ("09187654321", "ben@example.test"), "Carla": ("", "")})

    def test_a_wrong_number_or_email_saves_nobody_and_says_who(self):
        for wrong, message in (({"mobile": "123"}, "Person 2: Mobile number:"), ({"email": "nope"}, "Person 2: Email:")):
            response = self.sign_up([{"first_name": "Ben", "last_name": "Cruz", **wrong}])
            self.assertContains(response, message)
            self.assertEqual(InviteClaim.objects.count(), 0)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_76.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
