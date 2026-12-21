"""Finance releases an amount from the reports app: who may, when, and the optional remark that says why."""
import json

from django.test import TestCase

from cashier.models import RemarksList
from ops_reports.models import AuditLog
from ops_reports.tests_system import make_cashier_record, make_user


class UpdateAmountTests(TestCase):
    def setUp(self):
        self.finance = make_user("finance@example.org", "FI")
        self.leader = make_user("leader@example.org", "LE")
        self.pastor = make_user("pastor@example.org", "PTR")
        self.trip = make_cashier_record(self.leader)
        self.trip.approved_by = self.pastor
        self.trip.save()

    def post_amount(self, amount, remarks=None, trip=None):
        body = {"amount_released": amount}
        if remarks is not None:
            body["remarks"] = remarks
        return self.client.post(f"/update_amount/{(trip or self.trip).pk}/", data=json.dumps(body), content_type="application/json")

    def test_finance_changes_the_amount_and_the_remark_is_kept(self):
        self.client.force_login(self.finance)
        response = self.post_amount(120, "Two passengers were late")
        self.assertEqual(response.status_code, 200)
        self.trip.refresh_from_db()
        self.assertEqual(float(self.trip.amount_released), 120.0)
        self.assertEqual(RemarksList.objects.get(cashier=self.trip, user=self.finance).description, "Two passengers were late")
        self.assertTrue(AuditLog.objects.filter(action="update_amount", object_id=str(self.trip.pk)).exists())

    def test_the_remark_is_optional_and_an_empty_one_keeps_the_earlier_remark(self):
        self.client.force_login(self.finance)
        self.assertEqual(self.post_amount(100, "First reason").status_code, 200)
        self.assertEqual(self.post_amount(90).status_code, 200)
        self.assertEqual(RemarksList.objects.get(cashier=self.trip, user=self.finance).description, "First reason")
        self.assertEqual(self.post_amount(80, "Second reason").status_code, 200)
        self.assertEqual(RemarksList.objects.filter(cashier=self.trip, user=self.finance).count(), 1)
        self.assertEqual(RemarksList.objects.get(cashier=self.trip, user=self.finance).description, "Second reason")

    def test_a_leader_cannot_release_an_amount(self):
        self.client.force_login(self.leader)
        self.assertEqual(self.post_amount(500).status_code, 403)
        self.trip.refresh_from_db()
        self.assertEqual(float(self.trip.amount_released), 0.0)

    def test_a_trip_that_is_not_approved_or_is_already_verified_is_refused(self):
        self.client.force_login(self.finance)
        unapproved = make_cashier_record(self.leader)
        self.assertEqual(self.post_amount(50, trip=unapproved).status_code, 400)
        self.trip.completed = True
        self.trip.save()
        self.assertEqual(self.post_amount(50).status_code, 400)

    def test_a_negative_amount_or_a_too_long_remark_is_refused(self):
        self.client.force_login(self.finance)
        self.assertEqual(self.post_amount(-5).status_code, 400)
        self.assertEqual(self.post_amount(10, "x" * 301).status_code, 400)
        self.trip.refresh_from_db()
        self.assertEqual(float(self.trip.amount_released), 0.0)
