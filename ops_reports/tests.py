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
URL = "/reports/api/records/"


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
        body = self.client.get("/reports/api/users/").json()
        self.assertTrue(body["can_list"])
        self.assertEqual({u["email"] for u in body["users"]}, {"admin@example.org", "leader@example.org"})
        self.assertFalse(next(u for u in body["users"] if u["type"] == "LE")["reports_access"])

    def test_accountant_cannot_open_settings(self):
        self.client.force_login(self.make_user("acnt@example.org", "ACNT"))
        self.assertEqual(self.client.get("/reports/api/users/").status_code, 403)
        viewer = self.client.get(URL).json()["viewer"]
        self.assertFalse(viewer["can_settings"])

    def test_management_reads_reports_not_settings(self):
        self.client.force_login(self.make_user("mgmt@example.org", "MGMT", campus_id=2))
        res = self.client.get(URL)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["viewer"]["can_settings"])
        self.assertEqual(self.client.get("/reports/api/users/").status_code, 403)

    def test_leader_forbidden(self):
        self.client.force_login(self.make_user("le2@example.org", "LE"))
        self.assertEqual(self.client.get("/reports/api/users/").status_code, 403)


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

    def test_pastor_and_cashier_at_main_only_see_main(self):
        le = self.user("le3@example.org", "LE", self.main)
        self.booking(le, self.main)    # pending at Main
        self.booking(le, self.south)   # pending at South
        for i, type_ in enumerate(("PTR", "FI")):
            self.client.force_login(self.user(f"locked{i}@example.org", type_, self.main))
            body = self.client.get(URL + "?start_date=2026-11-01&end_date=2026-11-30").json()
            self.assertEqual([a["campus"] for a in body["approvals"]], ["Main"], type_)

    def test_accounting_sees_every_campus_wherever_assigned(self):
        le = self.user("le4@example.org", "LE", self.main)
        self.booking(le, self.main)
        self.booking(le, self.south)
        for email, campus in (("acnt@example.org", self.main), ("acnt-south@example.org", self.south)):
            self.client.force_login(self.user(email, "ACNT", campus))
            body = self.client.get(URL + "?start_date=2026-11-01&end_date=2026-11-30").json()
            self.assertEqual(sorted(a["campus"] for a in body["approvals"]), ["Main", "South"], email)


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
        base = {"id", "kind", "severity", "title", "detail", "action"}
        for i in out["insights"]:
            # Forecasts also carry structured numbers (`data`) so each role can word them for its own job.
            self.assertEqual(set(i), base | ({"data"} if i["kind"] == "forecast" else set()))

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_thin_history_makes_no_claims(self):
        from .insights import MIN_WEEKS
        recs, today = self.history(weeks=MIN_WEEKS - 1)  # one week short of what a campus needs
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
        # Structured numbers let each role word the forecast for its own job.
        self.assertEqual(f[0]["data"]["trend"], "rising")
        self.assertGreaterEqual(f[0]["data"]["expected"], f[0]["data"]["low"])


class OpsReportsRoutesAndAmountsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def make_user(self, email, type_):
        return get_user_model().objects.create_user(email=email, password="x", type=type_)

    def test_each_page_has_its_own_route(self):
        self.client.force_login(self.make_user("route@example.org", "ACNT"))
        self.assertEqual(self.client.get("/reports/").status_code, 200)
        self.assertEqual(self.client.get("/reports/approvals/").status_code, 200)
        self.assertEqual(self.client.get("/reports/records/").status_code, 200)

    def test_unknown_page_is_404(self):
        self.client.force_login(self.make_user("route2@example.org", "ACNT"))
        self.assertEqual(self.client.get("/reports/not-a-page/").status_code, 404)

    def test_leader_cannot_open_a_page_route(self):
        self.client.force_login(self.make_user("route3@example.org", "LE"))
        self.assertEqual(self.client.get("/reports/records/").status_code, 302)

    def test_route_list_matches_the_react_views(self):
        import re
        from pathlib import Path
        from .views import REPORT_VIEWS
        src = (Path(__file__).parent / "frontend" / "src" / "lib" / "types.ts").read_text(encoding="utf-8")
        listed = re.search(r"export const VIEWS: View\[\] = \[(.*?)\];", src, re.S).group(1)
        views = set(re.findall(r"'([a-z-]+)'", listed)) - {"overview"}
        self.assertEqual(views, REPORT_VIEWS)

    def test_pastor_gets_no_subsidy_amounts(self):
        self.client.force_login(self.make_user("ptr@example.org", "PTR"))
        body = self.client.get(URL + "?start_date=2026-01-01&end_date=2026-12-31").json()
        for rec in body["records"]:
            self.assertEqual(rec["subsidy_amount"], 0)
            self.assertEqual(rec["amount_released"], 0)


class ExtraInsightModelsTests(SimpleTestCase):
    """Demand, attendance, membership, allocation and data-quality models, on synthetic records."""

    def year_of_rides(self, weeks=40):
        """Members 1-20 ride every week, 21-40 stop after week 25, 41-60 ride every other week."""
        from datetime import timedelta
        first_monday = date(2026, 11, 30) - timedelta(weeks=weeks)
        records = []
        for week in range(weeks):
            day = first_monday + timedelta(weeks=week, days=6)
            riders = [m for m in range(1, 61) if m <= 20 or (m <= 40 and week < 25) or (m > 40 and week % 2 == 0)]
            for group_start in range(0, len(riders), 12):
                group = riders[group_start:group_start + 12]
                record = _rec(day, members=len(group))
                record["passengers"] = [{"name": f"Member {m}", "cop_id": f"COP{m}"} for m in group]
                record["vehicle_type"] = "Van"
                record["leader_name"] = f"Leader {group_start}"
                records.append(record)
        return records

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_year_of_history_adds_cards_without_names(self):
        records = self.year_of_rides()
        out = build_insights(records[-12:], date(2026, 11, 30), history=records)
        kinds = {i["kind"] for i in out["insights"]}
        self.assertTrue(kinds <= {"anomaly", "forecast", "rightsize", "risk", "noshow", "allocation", "membership", "quality"})
        text = " ".join(i["title"] + i["detail"] for i in out["insights"])
        self.assertNotIn("Member ", text)  # counts only, never a member's name
        self.assertNotIn("Leader ", text)

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_membership_finds_members_who_went_quiet(self):
        from datetime import timedelta
        from .insights_models import member_weeks, membership_outlook, _all_weeks
        records = self.year_of_rides()
        last_full = date(2026, 11, 23)
        summary, _note = membership_outlook(member_weeks(records, last_full), _all_weeks(records, last_full))
        self.assertTrue(summary)
        self.assertGreaterEqual(summary[0]["lapsing"], 15)  # members 21-40 stopped riding months ago

    def test_allocation_stays_inside_the_budget(self):
        from datetime import timedelta
        from .insights_models import subsidy_allocation
        last_full = date(2026, 11, 23)
        day = last_full + timedelta(days=6)
        records = [_rec(day, campus=campus, members=members, subsidy=500, released=0)
                   for campus, members in (("Main", 20), ("Main", 5), ("South", 12), ("South", 3), ("North", 9))]
        result = subsidy_allocation(records, last_full, budget=1000)
        self.assertFalse(result["covers_all"])
        self.assertLessEqual(sum(c["amount"] for c in result["campuses"]), 1000 + 1e-6)
        self.assertEqual({c["campus"] for c in result["campuses"]}, {"Main", "South", "North"})  # nobody is left out
        self.assertTrue(subsidy_allocation(records, last_full, budget=5000)["covers_all"])

    @skipUnless(HAS_SKLEARN, "scikit-learn not installed")
    def test_quality_review_catches_duplicates_and_overpayment(self):
        from .insights_models import quality_review
        today = date(2026, 11, 30)
        records = self.year_of_rides()
        records.append(dict(records[-1]))  # the same booking twice
        records.append({**records[-2], "subsidy_amount": 77, "leader_name": "Someone Else"})  # a subsidy amount no tier uses
        problems, _outliers, _drift, _note = quality_review(records, today)
        self.assertEqual(problems["duplicate_booking"], 1)
        self.assertEqual(problems["unknown_tier"], 1)


class MaintenanceModeAdminTests(TestCase):
    """The switch lives on the Django admin page and must reach the middleware, for staff and non-staff alike."""
    LEADER_PAGE = "/reports/"

    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        user_model = get_user_model()
        self.superuser = user_model.objects.create_superuser(email="root@example.org", password="x", type="ADMIN", campus_id=1)
        self.accountant = user_model.objects.create_user(email="acnt3@example.org", password="x", type="ACNT", campus_id=1)

    def tearDown(self):
        from django.core.cache import cache
        cache.clear()  # the maintenance state is cached for a few seconds; do not leak it into other tests

    def turn_maintenance(self, enabled, message="", expected_back=""):
        """Save the admin change form exactly as the browser would."""
        from .models import MaintenanceSetting
        MaintenanceSetting.objects.get_or_create(pk=MaintenanceSetting.SINGLE_ROW_ID)
        self.client.force_login(self.superuser)
        data = {"message": message, "expected_back": expected_back}
        if enabled:
            data["is_enabled"] = "on"
        response = self.client.post(f"/admin/ops_reports/maintenancesetting/{MaintenanceSetting.SINGLE_ROW_ID}/change/", data)
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["adminform"].form.errors)
        self.client.logout()

    def test_site_is_open_by_default(self):
        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(self.LEADER_PAGE).status_code, 200)

    def test_admin_changelist_creates_the_single_row(self):
        from .models import MaintenanceSetting
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get("/admin/ops_reports/maintenancesetting/").status_code, 200)
        self.assertEqual(MaintenanceSetting.objects.count(), 1)
        self.assertFalse(self.client.get("/admin/ops_reports/maintenancesetting/add/").status_code == 200)

    def test_enabling_in_admin_blocks_non_staff_with_custom_message(self):
        self.turn_maintenance(True, message="Upgrading the dashboard.", expected_back="around 4:30 PM")
        self.client.force_login(self.accountant)
        response = self.client.get(self.LEADER_PAGE)
        self.assertEqual(response.status_code, 503)
        self.assertContains(response, "Upgrading the dashboard.", status_code=503)
        self.assertContains(response, "around 4:30 PM", status_code=503)

    def test_only_the_system_admin_is_exempt(self):
        user_model = get_user_model()
        staff_admin = user_model.objects.create_user(email="staff@example.org", password="x", type="ADMIN", campus_id=1, is_staff=True)
        management = user_model.objects.create_user(email="mgmt@example.org", password="x", type="MGMT", campus_id=1)
        self.turn_maintenance(True)
        for blocked_user in (staff_admin, management):
            self.client.force_login(blocked_user)
            self.assertEqual(self.client.get(self.LEADER_PAGE).status_code, 503, blocked_user.email)
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(self.LEADER_PAGE).status_code, 200)

    def test_system_admin_and_admin_site_still_work_during_maintenance(self):
        self.turn_maintenance(True)
        self.client.force_login(self.superuser)
        self.assertEqual(self.client.get(self.LEADER_PAGE).status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_disabling_in_admin_reopens_the_site_and_records_who_did_it(self):
        from .models import MaintenanceSetting
        self.turn_maintenance(True)
        self.turn_maintenance(False)
        self.client.force_login(self.accountant)
        self.assertEqual(self.client.get(self.LEADER_PAGE).status_code, 200)
        self.assertEqual(MaintenanceSetting.objects.get().updated_by, self.superuser)

    def test_default_message_when_blank(self):
        self.turn_maintenance(True)
        self.client.force_login(self.accountant)
        self.assertContains(self.client.get(self.LEADER_PAGE), "scheduled maintenance", status_code=503)

    def test_settings_flag_still_forces_maintenance(self):
        from django.test import override_settings
        with override_settings(MAINTENANCE_MODE=True):
            self.client.force_login(self.accountant)
            self.assertEqual(self.client.get(self.LEADER_PAGE).status_code, 503)

    def test_missing_table_does_not_take_the_site_down(self):
        from unittest import mock
        from .maintenance import current_maintenance_state
        with mock.patch("ops_reports.models.MaintenanceSetting.objects") as manager:
            manager.filter.side_effect = Exception("no such table")
            self.assertFalse(current_maintenance_state()["enabled"])
