"""Release 1.24.24: fuller audit log (bookings, vouchers, members, invite sign-ups, emails, exports)."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from Account.brevo_email import send_notification_email
from cashier.models import Attendees, Campus, Cashier, InviteClaim, LeaderInvite, LeadersAttendees
from cashier.release_notes_data import RELEASES
from ops_reports.export_audit import ExportAuditMiddleware
from ops_reports.models import AuditLog

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


def entries(action):
    return list(AuditLog.objects.filter(action=action).order_by("id"))


class AuditCaptureTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.pastor = make_user("pastor@example.org", "PTR")
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True)


class BookingAndVoucherTests(AuditCaptureTestCase):
    def test_a_new_trip_is_recorded_with_leader_campus_and_date(self):
        trip = Cashier.objects.create(leader=self.leader, campus=self.leader.campus, date=timezone.localdate(), time_arrived=timezone.now())
        entry = entries("create_booking")[0]
        self.assertEqual((entry.model, entry.object_id, entry.new_value["leader"], entry.new_value["campus"]), ("Cashier", str(trip.pk), "leader@example.org", "Campus Main"))
        trip.remarks = "Changed"
        trip.save()
        self.assertEqual(len(entries("create_booking")), 1)

    def test_approving_records_the_voucher_without_its_code(self):
        trip = Cashier.objects.create(leader=self.leader, campus=self.leader.campus, date=timezone.localdate(), time_arrived=timezone.now())
        self.client.force_login(self.pastor)
        self.assertEqual(self.client.post(f"/{trip.id}/approve/").status_code, 200)
        entry = entries("create_voucher")[0]
        self.assertEqual((entry.actor, entry.new_value), (self.pastor, {"trip": trip.id}))
        voucher_code = trip.voucher_set.get().voucher_code if hasattr(trip, "voucher_set") else ""
        self.assertTrue(voucher_code)
        self.assertNotIn(voucher_code, json.dumps(list(AuditLog.objects.values_list("new_value", flat=True)), default=str))


class MembersAndInviteTests(AuditCaptureTestCase):
    def test_adding_and_removing_a_member_is_recorded(self):
        member = Attendees.objects.create(first_name="Ana", last_name="Cruz")
        link = LeadersAttendees.objects.create(attendee=member, leader=self.leader)
        self.assertEqual(entries("add_member")[0].new_value["leader"], "leader@example.org")
        self.assertIn("Ana", entries("add_member")[0].new_value["member"])
        LeadersAttendees.objects.filter(pk=link.pk).delete()
        self.assertEqual(entries("remove_member")[0].old_value["leader"], "leader@example.org")

    def test_invite_sign_up_and_the_leaders_decision_are_recorded(self):
        invite = LeaderInvite.objects.create(leader=self.leader, is_active=True)
        response = self.client.post(reverse("invite", args=[invite.token]), {"first_name": "Ben", "last_name": "Cruz", "mobile": "09171234567", "email": "ben@example.org", "middle_name": "", "cop_id": "",
                                                                             "extra_people": json.dumps([{"first_name": "Dan", "last_name": "Cruz"}])})
        self.assertContains(response, "Thank you!")
        sign_ups = entries("invite_sign_up")
        self.assertEqual([(entry.actor, entry.actor_email, entry.new_value["name"]) for entry in sign_ups], [(None, "ben@example.org", "Ben Cruz"), (None, "", "Dan Cruz")])  # 1.24.75: added people no longer borrow the signer email
        self.client.force_login(self.leader)
        ben, dan = InviteClaim.objects.order_by("id")
        self.assertEqual(self.client.post(f"/attendees/claims/{ben.id}/approve/").status_code, 200)
        self.assertEqual(self.client.post(f"/attendees/claims/{dan.id}/decline/").status_code, 200)
        approved, declined = entries("approve_invite_sign_up")[0], entries("decline_invite_sign_up")[0]
        self.assertEqual((approved.actor, approved.new_value["name"], declined.actor, declined.new_value["name"]), (self.leader, "Ben Cruz", self.leader, "Dan Cruz"))
        self.assertEqual(len(entries("add_member")), 1)


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class EmailTests(AuditCaptureTestCase):
    def test_a_notification_email_is_recorded_without_its_text(self):
        self.assertTrue(send_notification_email("3 bookings waiting", "SECRET BODY with Ana Cruz 350.00", ["pastor@example.org", "other@example.org"]))
        entry = entries("send_email")[0]
        self.assertEqual(entry.new_value, {"to": ["pastor@example.org", "other@example.org"], "recipients": 2, "subject": "3 bookings waiting", "sent": True})
        self.assertNotIn("SECRET BODY", json.dumps(entry.new_value))

    def test_a_long_recipient_list_is_counted_but_only_ten_are_listed(self):
        send_notification_email("Weekly report", "text", [f"person{number}@example.org" for number in range(25)])
        entry = entries("send_email")[0]
        self.assertEqual((len(entry.new_value["to"]), entry.new_value["recipients"]), (10, 25))


class ExportTests(AuditCaptureTestCase):
    def download(self, user, disposition, status=200):
        request = RequestFactory().get("/approval-history/2026-W51")
        request.user = user

        def export_page(_request):
            response = HttpResponse(b"file", status=status)
            if disposition:
                response["Content-Disposition"] = disposition
            return response
        return ExportAuditMiddleware(export_page)(request)

    def test_a_download_by_a_signed_in_person_is_recorded(self):
        self.download(self.pastor, 'attachment; filename="Cargo Report 2026 - CW51.xlsx"')
        entry = entries("export_download")[0]
        self.assertEqual((entry.actor, entry.new_value), (self.pastor, {"file": "Cargo Report 2026 - CW51.xlsx", "page": "/approval-history/2026-W51"}))

    def test_pages_failed_downloads_and_signed_out_people_are_not_recorded(self):
        from django.contrib.auth.models import AnonymousUser
        self.download(self.pastor, "")
        self.download(self.pastor, 'inline; filename="picture.jpg"')
        self.download(self.pastor, 'attachment; filename="x.xlsx"', status=500)
        self.download(AnonymousUser(), 'attachment; filename="x.xlsx"')
        self.assertEqual(entries("export_download"), [])

    def test_middleware_is_switched_on_after_the_request_context(self):
        middleware = settings.MIDDLEWARE
        self.assertEqual(middleware.index("ops_reports.export_audit.ExportAuditMiddleware"), middleware.index("ops_reports.request_context.CurrentRequestMiddleware") + 1)

    def test_reports_app_tells_the_portal_about_its_export(self):
        self.client.force_login(self.pastor)
        response = self.client.post("/reports/api/exports/log/", json.dumps({"file": "CarGO records 2026-12-21.xlsx", "rows": 42}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        entry = entries("export_download")[0]
        self.assertEqual((entry.actor, entry.new_value), (self.pastor, {"file": "CarGO records 2026-12-21.xlsx", "page": "Operations Intelligence", "rows": 42}))
        self.client.logout()
        self.assertEqual(self.client.post("/reports/api/exports/log/", "{}", content_type="application/json").status_code, 302)
        export_code = (FRONTEND_FOLDER / "src" / "lib" / "xlsxio.ts").read_text(encoding="utf-8")
        self.assertIn("logExport(filename, trips.length).catch(() => undefined);", export_code)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_25.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
