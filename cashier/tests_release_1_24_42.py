"""Release 1.24.42: finer audit log."""
import re
from pathlib import Path

from django.conf import settings
from django.core import mail
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from cashier.models import Attendees, CargoDetails, Cashier, LeadersAttendees, RemarksList
from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import AuditCaptureTestCase, entries, make_user


class FinerAuditLogTests(AuditCaptureTestCase):
    def new_trip(self):
        return Cashier.objects.create(leader=self.leader, campus=self.leader.campus, date=timezone.localdate(), time_arrived=timezone.now())

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_email_is_recorded_without_its_link(self):
        self.client.post(reverse("password_reset"), {"email": "leader@example.org"})
        self.assertEqual(len(mail.outbox), 1)
        entry = entries("send_email")[-1]
        self.assertEqual((entry.new_value["to"], entry.new_value["sent"]), (["leader@example.org"], True))
        self.assertTrue(entry.new_value["subject"])
        self.assertNotIn("/reset/", str(entry.new_value))

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_no_email_entry_when_the_address_has_no_account(self):
        self.client.post(reverse("password_reset"), {"email": "nobody@example.org"})
        self.assertEqual(entries("send_email"), [])
        self.assertEqual(len(entries("password_reset_request")), 1)

    def test_each_member_put_on_a_trip_is_recorded(self):
        trip = self.new_trip()
        member = Attendees.objects.create(first_name="Ana", last_name="Cruz")
        link = LeadersAttendees.objects.create(attendee=member, leader=self.leader)
        CargoDetails.objects.create(cashier=trip, cargo=link)
        entry = entries("add_trip_member")[0]
        self.assertEqual(entry.new_value["trip"], trip.id)
        self.assertIn("Ana", entry.new_value["member"])

    def test_a_remark_on_a_trip_is_recorded_under_its_writer(self):
        trip = self.new_trip()
        RemarksList.objects.create(cashier=trip, user=self.pastor, description="Checked with the leader")
        entry = entries("add_remark")[0]
        self.assertEqual((entry.actor, entry.new_value), (self.pastor, {"trip": trip.id, "remark": "Checked with the leader"}))

    def test_a_new_trip_shows_origin_vehicle_and_service(self):
        self.new_trip()
        self.assertLessEqual({"origin", "vehicle", "service"}, set(entries("create_booking")[0].new_value))

    def test_a_new_account_is_recorded_once(self):
        account = make_user("new-leader@example.org", "LE")
        created = [entry for entry in entries("create_account") if entry.object_id == str(account.pk)]
        self.assertEqual(len(created), 1)
        self.assertEqual((created[0].actor_email, created[0].new_value["type"]), ("new-leader@example.org", "LE"))
        account.first_name = "Changed"
        account.save()
        self.assertEqual(len([entry for entry in entries("create_account") if entry.object_id == str(account.pk)]), 1)

    def test_signing_out_is_recorded(self):
        self.client.force_login(self.leader)
        self.client.post(reverse("logout-cargo"))
        self.assertEqual(entries("sign_out")[0].actor, self.leader)

    def test_new_entries_read_in_plain_words(self):
        from ops_reports.audit_display import ACTION_LABELS
        for action in ("add_trip_member", "add_trip_photo", "add_remark", "create_account", "sign_out", "send_email", "create_booking"):
            self.assertIn(action, ACTION_LABELS)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_43.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
