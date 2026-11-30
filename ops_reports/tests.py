"""Contract tests: the API returns exactly the fields the React app reads, and only to allowed roles."""
from django.contrib.auth import get_user_model
from datetime import datetime
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

FIELDS = {
    "leader_name", "origin", "campus", "service_day", "service_time", "arrived_at",
    "vehicle_type", "members", "subsidy_amount", "amount_released", "remarks",
    "images", "passengers", "plate_num", "subsidy_type", "role_remarks",
}
URL = "/ops-reports/api/records/"


class OpsReportsApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def make_user(self, email, type_):
        return get_user_model().objects.create_user(email=email, password="x", type=type_)

    def test_requires_login(self):
        self.assertEqual(self.client.get(URL).status_code, 302)

    def test_leader_forbidden(self):
        self.client.force_login(self.make_user("leader@example.org", "LE"))
        self.assertEqual(self.client.get(URL).status_code, 403)

    def test_accountant_gets_contract(self):
        self.client.force_login(self.make_user("acnt@example.org", "ACNT"))
        res = self.client.get(URL + "?start_date=2026-01-01&end_date=2026-12-31")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIn("exported_at", body)
        self.assertIsInstance(body["approvals"], list)
        for rec in body["records"]:
            self.assertEqual(set(rec), FIELDS)

    def test_bad_date(self):
        self.client.force_login(self.make_user("acnt2@example.org", "ACNT"))
        self.assertEqual(self.client.get(URL + "?start_date=nope").status_code, 400)


class OpsReportsUsersApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        Campus.objects.get_or_create(id=2, defaults={"name": "Campus South"})

    def make_user(self, email, type_, campus_id=1):
        return get_user_model().objects.create_user(email=email, password="x", type=type_, campus_id=campus_id)

    def test_admin_sees_users(self):
        self.client.force_login(self.make_user("admin@example.org", "ADMIN"))
        self.make_user("leader@example.org", "LE")
        body = self.client.get("/ops-reports/api/users/").json()
        self.assertTrue(body["can_list"])
        self.assertEqual({u["email"] for u in body["users"]}, {"admin@example.org", "leader@example.org"})
        self.assertFalse(next(u for u in body["users"] if u["type"] == "LE")["reports_access"])

    def test_accountant_cannot_open_settings(self):
        self.client.force_login(self.make_user("acnt@example.org", "ACNT"))
        self.assertEqual(self.client.get("/ops-reports/api/users/").status_code, 403)
        viewer = self.client.get(URL).json()["viewer"]
        self.assertFalse(viewer["can_settings"])

    def test_management_reads_reports_not_settings(self):
        self.client.force_login(self.make_user("mgmt@example.org", "MGMT", campus_id=2))
        res = self.client.get(URL)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["viewer"]["can_settings"])
        self.assertEqual(self.client.get("/ops-reports/api/users/").status_code, 403)

    def test_leader_forbidden(self):
        self.client.force_login(self.make_user("le2@example.org", "LE"))
        self.assertEqual(self.client.get("/ops-reports/api/users/").status_code, 403)


class ToRecordTests(SimpleTestCase):
    """to_record() maps a cashier entry to the JSON the React app reads (no database needed)."""

    def cashier(self, **over):
        base = dict(
            leader=SimpleNamespace(first_name="Ana", last_name="Cruz"),
            start_location=SimpleNamespace(name="Main (Pasay)"),
            campus=SimpleNamespace(name="Campus Main"),
            vehicle=SimpleNamespace(name="Jeep"),
            subsidy_type=SimpleNamespace(name="Regular"),
            plate_num="ABC 1234",
            service_schedule=None,
            time_arrived=timezone.make_aware(datetime(2026, 11, 29, 15, 37)),
            subsidy_amount=200, amount_released=0, remarks="LATE - 52 mins",
            images=SimpleNamespace(all=lambda: []),
        )
        base.update(over)
        return SimpleNamespace(**base)

    def test_new_fields(self):
        from .views import to_record
        remarks = {"PTR": {"text": "OK", "by": "Pastor P", "at": "2026-11-29T16:00"}}
        att = [SimpleNamespace(first_name="Zed", middle_name="", last_name="Yu", cop_id=7),
               SimpleNamespace(first_name="Amy", middle_name="B", last_name="Lim", cop_id=None)]
        rec = to_record(self.cashier(), att, request=None, role_remarks=remarks)
        self.assertEqual(set(rec), FIELDS)
        self.assertEqual(rec["plate_num"], "ABC 1234")
        self.assertEqual(rec["subsidy_type"], "Regular")
        self.assertEqual(rec["members"], 2)
        self.assertEqual([p["name"] for p in rec["passengers"]], ["Amy B Lim", "Zed Yu"])
        self.assertEqual(rec["role_remarks"]["PTR"]["text"], "OK")
        self.assertIsNone(rec["role_remarks"]["FI"])
        self.assertIsNone(rec["role_remarks"]["ACNT"])

    def test_missing_optional_values(self):
        from .views import to_record
        rec = to_record(self.cashier(plate_num=None, subsidy_type=None), [], request=None)
        self.assertEqual(rec["plate_num"], "")
        self.assertEqual(rec["subsidy_type"], "")
        self.assertEqual(rec["role_remarks"], {"PTR": None, "FI": None, "ACNT": None})


class ApprovalsQueueTests(TestCase):
    """Pending/rejected bookings are sent separately; records stay approved-only."""

    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        cls.main, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        cls.south, _ = Campus.objects.get_or_create(id=2, defaults={"name": "Campus South"})

    def user(self, email, type_, campus):
        return get_user_model().objects.create_user(email=email, password="x", type=type_, campus=campus)

    def booking(self, leader, campus, **kw):
        from datetime import date
        from cashier.models import Cashier
        return Cashier.objects.create(leader=leader, campus=campus, date=date(2026, 11, 22),
                                      time_arrived=timezone.make_aware(datetime(2026, 11, 22, 10, 0)), **kw)

    def test_counts_split_by_status_and_campus(self):
        admin = self.user("admin@example.org", "ADMIN", self.main)
        le = self.user("le@example.org", "LE", self.south)
        self.booking(le, self.south, approved_by=admin)
        self.booking(le, self.south)                    # pending
        self.booking(le, self.south, rejected=True)     # rejected
        self.client.force_login(admin)
        body = self.client.get(URL + "?start_date=2026-11-01&end_date=2026-11-30").json()
        self.assertEqual(len(body["records"]), 1)
        self.assertEqual(sorted(a["status"] for a in body["approvals"]), ["pending", "rejected"])
        self.assertTrue(all(a["campus"] == "South" for a in body["approvals"]))
        self.assertEqual(set(body["approvals"][0]), {"date", "campus", "service_day", "service_time", "status"})

    def test_campus_user_only_sees_own_campus(self):
        admin = self.user("admin2@example.org", "ADMIN", self.main)
        cashier = self.user("fi@example.org", "FI", self.south)
        le = self.user("le2@example.org", "LE", self.main)
        self.booking(le, self.main)    # pending at Main
        self.booking(le, self.south)   # pending at South
        self.client.force_login(cashier)
        body = self.client.get(URL + "?start_date=2026-11-01&end_date=2026-11-30").json()
        self.assertEqual([a["campus"] for a in body["approvals"]], ["South"])
