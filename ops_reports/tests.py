"""Contract tests: the API returns exactly the fields the React app reads, and only to allowed roles."""
from django.contrib.auth import get_user_model
from datetime import date, datetime
from unittest import skipUnless
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from .insights import build_insights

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


try:
    import sklearn  # noqa: F401
    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False


def _rec(day, campus="Main", members=12, subsidy=500, released=500, remarks="", svc=("Sunday", "9:00 AM")):
    return {"arrived_at": f"{day.isoformat()}T09:00", "campus": campus, "members": members,
            "subsidy_amount": subsidy, "amount_released": released, "remarks": remarks,
            "service_day": svc[0], "service_time": svc[1]}


class InsightsTests(SimpleTestCase):
    """Model-based recommendations: pure functions over record dicts."""

    def history(self, weeks=12, spike=False):
        from datetime import timedelta
        monday = date(2026, 11, 30)  # a Monday; the running week is left out by build_insights
        recs = []
        for i in range(weeks, 0, -1):
            day = monday - timedelta(weeks=i) + timedelta(days=6)
            for campus in ("Main", "South", "North"):
                n = 8 + (i % 3)
                for k in range(n):
                    bad = spike and i == 1 and campus == "South"
                    recs.append(_rec(day, campus, released=0 if bad else 500, remarks="LATE - 12 mins" if bad else ""))
        return recs, monday

    def test_no_history_is_not_an_error(self):
        out = build_insights([], date(2026, 11, 30))
        self.assertEqual(out["insights"], [])

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_flags_unusual_week(self):
        recs, today = self.history(spike=True)
        out = build_insights(recs, today)
        self.assertTrue(out["available"])
        self.assertEqual(out["last_week"], "2026-11-23")  # the Monday of the last complete week
        titles = " ".join(i["title"] for i in out["insights"])
        self.assertIn("South", titles)
        self.assertEqual(out["insights"][0]["kind"], "anomaly")
        for i in out["insights"]:
            self.assertEqual(set(i), {"id", "kind", "severity", "title", "detail", "action"})

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_thin_history_makes_no_claims(self):
        recs, today = self.history(weeks=3)
        out = build_insights(recs, today)
        self.assertEqual([i for i in out["insights"] if i["kind"] in ("anomaly", "forecast")], [])

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_forecast_follows_a_trend(self):
        from datetime import timedelta
        monday = date(2026, 11, 30)
        recs = []
        for i in range(10, 0, -1):
            day = monday - timedelta(weeks=i) + timedelta(days=6)
            recs += [_rec(day) for _ in range(5 + (10 - i))]  # growing every week
        out = build_insights(recs, monday)
        f = [x for x in out["insights"] if x["kind"] == "forecast"]
        self.assertTrue(f and "rising" in f[0]["detail"])
