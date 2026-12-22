"""Invite link: mobile and email are optional, mistakes are outlined, no splash screen."""
import json

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from cashier.models import Campus, InviteClaim, LeaderInvite

SIGNER = {"first_name": "Ana", "middle_name": "", "last_name": "Cruz", "mobile": "", "email": "", "cop_id": ""}


class InviteSignUpTests(TestCase):
    def setUp(self):
        cache.clear()
        campus = Campus.objects.create(name="Invite Test Campus")
        leader = get_user_model().objects.create_user(
            email="invite-leader@example.test", password="Invite-test-Passw0rd!", type="LE", campus=campus,
            is_active_leader=True, first_name="Grace", last_name="Lim")
        self.invite = LeaderInvite.objects.create(leader=leader)
        self.invite_url = reverse("invite", args=[self.invite.token])

    def test_sign_up_without_mobile_or_email_shows_the_confirmation(self):
        response = self.client.post(self.invite_url, SIGNER)
        self.assertContains(response, "Thank you!")
        claim = InviteClaim.objects.get()
        self.assertEqual((claim.mobile, claim.email), ("", ""))

    def test_same_name_twice_without_mobile_is_refused_and_outlined(self):
        self.client.post(self.invite_url, SIGNER)
        response = self.client.post(self.invite_url, SIGNER)
        self.assertContains(response, "already been submitted")
        self.assertContains(response, "is-invalid")
        self.assertEqual(InviteClaim.objects.count(), 1)

    def test_wrong_mobile_is_outlined(self):
        response = self.client.post(self.invite_url, {**SIGNER, "mobile": "123"})
        self.assertContains(response, "form-control is-invalid")
        self.assertEqual(InviteClaim.objects.count(), 0)

    def test_mistake_of_another_person_names_the_field_to_outline(self):
        people = json.dumps([{"first_name": "Ben", "last_name": ""}])
        response = self.client.post(self.invite_url, {**SIGNER, "extra_people": people})
        self.assertEqual(response.context["invalid_person"], {"position": 2, "fields": ["last_name"]})
        self.assertEqual(InviteClaim.objects.count(), 0)

    def test_invite_pages_have_no_splash_screen(self):
        self.assertNotContains(self.client.get(self.invite_url), "cargo-loader")
        self.assertNotContains(self.client.post(self.invite_url, SIGNER), "cargo-loader")
