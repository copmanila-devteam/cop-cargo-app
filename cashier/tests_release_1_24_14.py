"""Release 1.24.14: Approve and Reject ask for Remarks (optional on Approve, required on Reject)."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Campus, Cashier, RemarksList, Voucher
from cashier.release_notes_data import RELEASES
from cashier.remarks_views import DECISION_REMARK_MAX_LENGTH, REJECTION_NEEDS_A_REASON, get_role_remarks
from ops_reports.models import AuditLog

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=user_type, campus=campus, **extra_fields)


class DecisionTestCase(TestCase):
    def setUp(self):
        self.pastor = make_user("pastor@example.org", "PTR", first_name="Paul", last_name="Reyes")
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True)
        self.client.force_login(self.pastor)

    def post_decision(self, url, remarks=None):
        if remarks is None:
            return self.client.post(url)  # the way a page from before this release would call it
        return self.client.post(url, json.dumps({"remarks": remarks}), content_type="application/json")


class TripDecisionRemarksTests(DecisionTestCase):
    def setUp(self):
        super().setUp()
        self.trip = Cashier.objects.create(leader=self.leader, campus=self.pastor.campus, date=timezone.localdate(), time_arrived=timezone.now())

    def test_approve_with_remarks_saves_the_pastor_remark_on_the_trip(self):
        response = self.post_decision(f"/{self.trip.id}/approve/", "  Checked with the leader by phone.  ")
        self.assertEqual((response.status_code, response.json()["success"]), (200, True))
        self.trip.refresh_from_db()
        self.assertEqual(self.trip.approved_by, self.pastor)
        self.assertEqual(get_role_remarks(self.trip)["PTR"]["description"], "Checked with the leader by phone.")

    def test_approve_without_remarks_still_works_and_saves_no_remark(self):
        for remarks in (None, "", "   "):
            trip = Cashier.objects.create(leader=self.leader, campus=self.pastor.campus, date=timezone.localdate(), time_arrived=timezone.now())
            self.assertEqual(self.post_decision(f"/{trip.id}/approve/", remarks).status_code, 200, repr(remarks))
            trip.refresh_from_db()
            self.assertEqual(trip.approved_by, self.pastor)
        self.assertEqual(RemarksList.objects.count(), 0)

    def test_reject_needs_a_reason(self):
        for remarks in (None, "", "   "):
            response = self.post_decision(f"/{self.trip.id}/reject/", remarks)
            self.assertEqual((response.status_code, response.json()), (400, {"success": False, "message": REJECTION_NEEDS_A_REASON}), repr(remarks))
        self.trip.refresh_from_db()
        self.assertFalse(self.trip.rejected)
        self.assertEqual(RemarksList.objects.count(), 0)

    def test_reject_with_a_reason_rejects_and_saves_it(self):
        response = self.post_decision(f"/{self.trip.id}/reject/", "Wrong service was chosen.")
        self.assertEqual((response.status_code, response.json()["success"]), (200, True))
        self.trip.refresh_from_db()
        self.assertTrue(self.trip.rejected)
        self.assertEqual(get_role_remarks(self.trip)["PTR"]["description"], "Wrong service was chosen.")
        self.assertEqual(get_role_remarks(self.trip)["PTR"]["user_name"], "Paul Reyes")

    def test_remarks_longer_than_the_limit_are_refused_before_anything_changes(self):
        too_long = "x" * (DECISION_REMARK_MAX_LENGTH + 1)
        self.assertEqual(self.post_decision(f"/{self.trip.id}/approve/", too_long).status_code, 400)
        self.assertEqual(self.post_decision(f"/{self.trip.id}/reject/", too_long).status_code, 400)
        self.trip.refresh_from_db()
        self.assertEqual((self.trip.approved_by, self.trip.rejected, Voucher.objects.count(), RemarksList.objects.count()), (None, False, 0, 0))

    def test_unreadable_body_is_refused(self):
        response = self.client.post(f"/{self.trip.id}/reject/", "{not json", content_type="application/json")
        self.assertEqual(response.status_code, 400)

    def test_rejecting_an_approved_trip_does_not_save_the_reason(self):
        self.post_decision(f"/{self.trip.id}/approve/", "")
        self.post_decision(f"/{self.trip.id}/reject/", "Too late.")
        self.trip.refresh_from_db()
        self.assertFalse(self.trip.rejected)
        self.assertEqual(RemarksList.objects.count(), 0)

    def test_a_leader_still_cannot_decide(self):
        self.client.force_login(self.leader)
        self.assertEqual(self.post_decision(f"/{self.trip.id}/reject/", "No.").status_code, 403)
        self.assertEqual(self.post_decision(f"/{self.trip.id}/approve/", "Yes.").status_code, 403)


class LeaderAccountDecisionRemarksTests(DecisionTestCase):
    def setUp(self):
        super().setUp()
        self.new_leader = make_user("newleader@example.org", "LE")

    def test_approve_records_the_remarks_in_the_audit_log(self):
        self.assertEqual(self.post_decision(f"/leader/{self.new_leader.id}/approve/", "Known Go Group leader.").status_code, 200)
        self.new_leader.refresh_from_db()
        self.assertTrue(self.new_leader.is_active_leader)
        entry = AuditLog.objects.get(action="leader_account_approved")
        self.assertEqual((entry.actor, entry.object_id, entry.new_value), (self.pastor, str(self.new_leader.id), {"leader": "newleader@example.org", "remarks": "Known Go Group leader."}))

    def test_reject_needs_a_reason_and_records_it(self):
        refused = self.post_decision(f"/leader/{self.new_leader.id}/reject/", "")
        self.assertEqual((refused.status_code, refused.json()["message"]), (400, REJECTION_NEEDS_A_REASON))
        self.new_leader.refresh_from_db()
        self.assertTrue(self.new_leader.is_active)
        self.assertEqual(self.post_decision(f"/leader/{self.new_leader.id}/reject/", "Not a Go Group leader.").status_code, 200)
        self.new_leader.refresh_from_db()
        self.assertFalse(self.new_leader.is_active)
        self.assertEqual(AuditLog.objects.get(action="leader_account_rejected").new_value["remarks"], "Not a Go Group leader.")


class DecisionPagesTests(TestCase):
    def test_pastor_pages_have_the_remarks_boxes_and_send_them(self):
        self.client.force_login(make_user("pastor2@example.org", "PTR"))
        for url in ("/approvals_list/", "/leaders/approvals_list/"):
            page = self.client.get(url).content.decode()
            for expected in ('id="approvalRemarks"', 'id="rejectionRemarks"', 'id="rejectionRemarksError"', "Remarks (Optional)", "Reason for rejecting",
                             "body: JSON.stringify({ remarks: approvalRemarks })", "body: JSON.stringify({ remarks: rejectionRemarks })"):
                self.assertIn(expected, page, f"{url}: {expected}")
            self.assertNotIn("Directly", page, url)
            self.assertEqual(page.count("'Content-Type': 'application/json' },"), 2, url)

    def test_reports_app_asks_for_remarks(self):
        records_page = (FRONTEND_FOLDER / "src" / "pages" / "Records.tsx").read_text(encoding="utf-8")
        for expected in ("'Reason for rejecting' : 'Remarks (Optional)'", "disabled={isWorking || isReasonMissing}", "rejectBooking(booking.id, remarks)", "rejectLeader(leader.id, remarks)"):
            self.assertIn(expected, records_page)
        self.assertIn("body: JSON.stringify({ remarks })", (FRONTEND_FOLDER / "src" / "lib" / "api.ts").read_text(encoding="utf-8"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_15.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
