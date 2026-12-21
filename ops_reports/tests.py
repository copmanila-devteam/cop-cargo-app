"""Contract tests: the API returns exactly the fields the React app reads, and only to allowed roles."""
from django.contrib.auth import get_user_model
from datetime import date, datetime
from unittest import skipUnless
from types import SimpleNamespace

from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from .insights import build_insights

FIELDS = {
    "cashier_id", "leader_name", "origin", "campus", "service_day", "service_time", "arrived_at",
    "vehicle_type", "members", "subsidy_amount", "amount_released", "remarks",
    "images", "passengers", "plate_num", "subsidy_type", "role_remarks",
    "event", "capacity", "voucher", "completed",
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
        response = self.client.get(URL + "?start_date=2026-01-01&end_date=2026-12-31")
        self.assertEqual(response.status_code, 200)
        body = response.json()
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
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["viewer"]["can_settings"])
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

    def test_event_capacity_voucher_and_completed_are_sent(self):
        from .views import to_record
        voucher_relation = SimpleNamespace(all=lambda: [SimpleNamespace(voucher_code="qkare8z")])
        cashier = self.cashier(event=SimpleNamespace(name="Special Event: Build Them Up Weekend"), capacity=16, completed=True, voucher_set=voucher_relation)
        record = to_record(cashier, [], request=None)
        self.assertEqual(record["event"], "Special Event: Build Them Up Weekend")
        self.assertEqual(record["capacity"], 16)
        self.assertEqual(record["voucher"], "qkare8z")
        self.assertTrue(record["completed"])

    def test_regular_service_has_no_event_and_no_voucher(self):
        from .views import to_record
        record = to_record(self.cashier(), [], request=None)
        self.assertEqual((record["event"], record["capacity"], record["voucher"], record["completed"]), ("", 0, "", False))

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
        # Release 1.24.5 added the leader who booked, so Trip Approvals can name who is waiting
        self.assertEqual(set(body["approvals"][0]), {"date", "campus", "service_day", "service_time", "status", "leader"})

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


class RecordsCacheTests(TestCase):
    """The records API keeps its answer for a short time, shared by people with the same role and campus."""
    URL_WITH_DATES = URL + "?start_date=2026-01-01&end_date=2026-12-31"
    RECORD_WITH_AMOUNTS = {"leader_name": "Ana Cruz", "subsidy_amount": 200, "amount_released": 100}

    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

    def make_user(self, email, type_):
        return get_user_model().objects.create_user(email=email, password="x", type=type_)

    def get_as(self, user):
        self.client.force_login(user)
        return self.client.get(self.URL_WITH_DATES)

    def patched_sources(self):
        from unittest import mock
        return (mock.patch("ops_reports.views.collect_records", return_value=[dict(self.RECORD_WITH_AMOUNTS)]),
                mock.patch("ops_reports.views.approvals_queue", return_value=[]))

    def test_second_request_is_served_from_the_cache(self):
        collect, approvals = self.patched_sources()
        with collect as collect_mock, approvals:
            self.get_as(self.make_user("first@example.org", "ACNT"))
            self.get_as(self.make_user("second@example.org", "ACNT"))
        self.assertEqual(collect_mock.call_count, 1)

    def test_changing_cashier_data_rebuilds_the_records(self):
        from django.db.models.signals import post_save
        from cashier.models import Cashier
        collect, approvals = self.patched_sources()
        with collect as collect_mock, approvals:
            accountant = self.make_user("rebuild@example.org", "ACNT")
            self.get_as(accountant)
            post_save.send(sender=Cashier, instance=None, created=True)
            self.get_as(accountant)
        self.assertEqual(collect_mock.call_count, 2)

    def test_hiding_amounts_for_a_pastor_does_not_change_the_cached_records(self):
        collect, approvals = self.patched_sources()
        with collect, approvals:
            pastor_records = self.get_as(self.make_user("pastor@example.org", "PTR")).json()["records"]
            accountant_records = self.get_as(self.make_user("acct@example.org", "ACNT")).json()["records"]
        self.assertEqual(pastor_records[0]["amount_released"], 0)
        self.assertEqual(accountant_records[0]["amount_released"], 100)

    def test_different_roles_do_not_share_an_entry(self):
        collect, approvals = self.patched_sources()
        with collect as collect_mock, approvals:
            self.get_as(self.make_user("a@example.org", "ACNT"))
            self.get_as(self.make_user("m@example.org", "MGMT"))
        self.assertEqual(collect_mock.call_count, 2)


class IssuesApiTests(TestCase):
    """Operations Admin and System Admin work the issues; nobody else can see or change them."""
    ISSUES_URL = "/reports/api/issues/"

    def setUp(self):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.operations_admin = get_user_model().objects.create_user(email="ops@example.org", password="x", type="MGMT")
        self.client.force_login(self.operations_admin)

    def post_json(self, url, payload):
        import json
        return self.client.post(url, data=json.dumps(payload), content_type="application/json")

    def test_pastor_cashier_and_accountant_are_refused(self):
        for index, user_type in enumerate(["PTR", "FI", "ACNT"]):
            self.client.force_login(get_user_model().objects.create_user(email=f"other{index}@example.org", password="x", type=user_type))
            self.assertEqual(self.client.get(self.ISSUES_URL).status_code, 403)
            self.assertEqual(self.post_json(self.ISSUES_URL, {"subject": "x"}).status_code, 403)

    def test_log_an_issue_and_list_it(self):
        created = self.post_json(self.ISSUES_URL, {"subject": "Van never arrived", "campus": "Main", "message": "Reported by the leader."})
        self.assertEqual(created.status_code, 201)
        listing = self.client.get(self.ISSUES_URL).json()
        self.assertEqual([(issue["subject"], issue["campus"], issue["status"], issue["message_count"]) for issue in listing["issues"]],
                         [("Van never arrived", "Main", "open", 1)])
        self.assertIn("Main", listing["campuses"])
        self.assertEqual([person["id"] for person in listing["assignees"]], [self.operations_admin.id])

    def test_subject_is_required_and_campus_must_exist(self):
        self.assertEqual(self.post_json(self.ISSUES_URL, {"subject": "  "}).status_code, 400)
        self.assertEqual(self.post_json(self.ISSUES_URL, {"subject": "x", "campus": "Nowhere"}).status_code, 400)

    def test_assign_resolve_and_reply(self):
        issue_id = self.post_json(self.ISSUES_URL, {"subject": "Late payout"}).json()["issue"]["id"]
        detail_url = f"{self.ISSUES_URL}{issue_id}/"
        changed = self.post_json(detail_url, {"status": "resolved", "assigned_to": self.operations_admin.id, "message": "Paid today."}).json()
        self.assertEqual(changed["issue"]["status"], "resolved")
        self.assertTrue(changed["issue"]["resolved_at"])
        self.assertEqual(changed["issue"]["assigned_to"], self.operations_admin.id)
        self.assertEqual([message["body"] for message in changed["messages"]], ["Paid today."])
        reopened = self.post_json(detail_url, {"status": "open"}).json()
        self.assertEqual(reopened["issue"]["resolved_at"], "")

    def test_bad_status_unknown_assignee_and_missing_issue(self):
        issue_id = self.post_json(self.ISSUES_URL, {"subject": "Something"}).json()["issue"]["id"]
        detail_url = f"{self.ISSUES_URL}{issue_id}/"
        self.assertEqual(self.post_json(detail_url, {"status": "banana"}).status_code, 400)
        pastor = get_user_model().objects.create_user(email="pastor@example.org", password="x", type="PTR")
        self.assertEqual(self.post_json(detail_url, {"assigned_to": pastor.id}).status_code, 400)
        self.assertEqual(self.client.get(f"{self.ISSUES_URL}999999/").status_code, 404)


class InsightsCacheTests(TestCase):
    """The slow model run is shared, survives trip edits, and an old result is shown while a new one is built."""
    def setUp(self):
        from django.core.cache import cache
        from cashier.models import Campus
        cache.clear()
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.client.force_login(get_user_model().objects.create_user(email="ins@example.org", password="x", type="MGMT"))

    def test_second_request_reuses_the_result_even_after_a_trip_changes(self):
        from unittest import mock
        from django.db.models.signals import post_save
        from cashier.models import Cashier
        with mock.patch("ops_reports.views.build_insights_for_viewer", return_value={"available": True, "insights": []}) as build:
            self.client.get("/reports/api/insights/")
            post_save.send(sender=Cashier, instance=None, created=True)
            self.client.get("/reports/api/insights/")
        self.assertEqual(build.call_count, 1)

    def test_old_result_is_returned_at_once_and_rebuilt_in_the_background(self):
        from datetime import datetime, timezone as dt_timezone
        from unittest import mock
        from django.utils import timezone
        from ops_reports import views
        # The result is kept per day, so the day is held still: the jump ahead must not cross midnight.
        same_day = mock.patch("django.utils.timezone.localdate", return_value=timezone.localdate())
        with same_day, mock.patch("ops_reports.views.build_insights_for_viewer", return_value={"available": True, "insights": [], "tag": "old"}):
            self.client.get("/reports/api/insights/")
        later = timezone.now().timestamp() + views.INSIGHT_CACHE_SECONDS + 5
        started = []
        with same_day, mock.patch("ops_reports.views.build_insights_for_viewer", return_value={"available": True, "insights": [], "tag": "new"}), \
             mock.patch("ops_reports.views.start_in_background", side_effect=lambda work: started.append(work)), \
             mock.patch("django.utils.timezone.now", return_value=datetime.fromtimestamp(later, tz=dt_timezone.utc)):
            answer = self.client.get("/reports/api/insights/").json()
            self.assertEqual(answer["tag"], "old")
            self.assertEqual(len(started), 1)
            self.assertEqual(started[0]()["tag"], "new")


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
        # Release 1.24.1: a role without the reports sees the no-access page instead of being sent away silently.
        self.assertEqual(self.client.get("/reports/records/").status_code, 403)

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


class PastorAndCashierLandingTests(TestCase):
    """Pastor and Cashier open on their own records, show their campus, and only see their own campus' leaders."""

    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        Campus.objects.get_or_create(id=2, defaults={"name": "Campus South"})

    def make_user(self, email, type_, campus_id=1):
        return get_user_model().objects.create_user(email=email, password="x", type=type_, campus_id=campus_id)

    def test_pastor_and_cashier_open_on_their_records(self):
        for type_ in ("PTR", "FI"):
            self.client.force_login(self.make_user(f"{type_.lower()}@example.org", type_))
            response = self.client.get("/reports/")
            self.assertRedirects(response, "/reports/records/", fetch_redirect_response=False)

    def test_overview_is_still_reachable_with_the_flag(self):
        self.client.force_login(self.make_user("ptr2@example.org", "PTR"))
        self.assertEqual(self.client.get("/reports/?overview=1").status_code, 200)

    def test_accounting_still_opens_on_the_overview(self):
        self.client.force_login(self.make_user("acnt@example.org", "ACNT"))
        self.assertEqual(self.client.get("/reports/").status_code, 200)

    def test_viewer_carries_the_assigned_campus(self):
        self.client.force_login(self.make_user("ptr3@example.org", "PTR", campus_id=2))
        self.assertEqual(self.client.get(URL).json()["viewer"]["campus"], "Campus South")

    def test_pastor_only_lists_leaders_of_their_own_campus(self):
        main_leader = self.make_user("le-main@example.org", "LE", campus_id=1)
        south_leader = self.make_user("le-south@example.org", "LE", campus_id=2)
        get_user_model().objects.filter(id__in=[main_leader.id, south_leader.id]).update(is_active_leader=False)
        self.client.force_login(self.make_user("ptr4@example.org", "PTR", campus_id=2))
        emails = [leader["email"] for leader in self.client.get("/leaders/api/list/").json()["leaders"]]
        self.assertEqual(emails, ["le-south@example.org"])


class PastorWeekExportTests(TestCase):
    """The Pastor's Export in Operations Intelligence posts to the same page and Excel file as the original Approval history page."""
    EXPORT_URL = "/approval-history/"

    @classmethod
    def setUpTestData(cls):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})

    def make_user(self, email, type_):
        return get_user_model().objects.create_user(email=email, password="x", type=type_, campus_id=1)

    def test_pastor_downloads_an_excel_file_for_the_chosen_week(self):
        self.client.force_login(self.make_user("ptr-export@example.org", "PTR"))
        response = self.client.post(self.EXPORT_URL, {"week": "Week 12"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("spreadsheetml.sheet", response["Content-Type"])
        self.assertIn("Week 12.xlsx", response["Content-Disposition"])

    def test_every_week_the_button_offers_is_accepted(self):
        self.client.force_login(self.make_user("ptr-weeks@example.org", "PTR"))
        for week_number in (1, 26, 52):
            self.assertEqual(self.client.post(self.EXPORT_URL, {"week": f"Week {week_number}"}).status_code, 200)

    def test_other_roles_are_sent_away_from_the_export(self):
        self.client.force_login(self.make_user("acnt-export@example.org", "ACNT"))
        self.assertEqual(self.client.post(self.EXPORT_URL, {"week": "Week 1"}).status_code, 403)  # 1.24.1: no-access page

    def test_react_export_form_matches_the_portal_form(self):
        """Same address, same field names and same 52 week names as ReportFilterForm, shown to the Pastor only."""
        import re
        from pathlib import Path
        source = (Path(__file__).parent / "frontend" / "src" / "pages" / "Records.tsx").read_text(encoding="utf-8")
        self.assertIn('method="POST" action="/approval-history/"', source)
        self.assertIn('name="csrfmiddlewaretoken"', source)
        self.assertIn('name="week"', source)
        # Release 1.24.5: the week names moved to lib/exportWeeks.ts, which also gives each week its dates
        export_weeks_source = (Path(__file__).parent / "frontend" / "src" / "lib" / "exportWeeks.ts").read_text(encoding="utf-8")
        self.assertIn("weeksInCalendarYear(year)", export_weeks_source)  # 1.24.7: Monday-to-Sunday calendar weeks, 52 or 53 a year
        self.assertIn("`Week ${weekNumber}`", export_weeks_source)
        self.assertIn("value={week.name}", source)
        self.assertIn("roleFromViewer(VIEWER) === 'pastor' ? <WeekExportForm />", source)

    def test_served_page_points_at_a_bundle_that_exists(self):
        import re
        from pathlib import Path
        base = Path(__file__).resolve().parent.parent
        page = (base / "templates" / "ops_reports" / "index.html").read_text(encoding="utf-8")
        for asset in re.findall(r"/static/ops_reports/assets/([\w.-]+)", page):
            self.assertTrue((base / "static" / "ops_reports" / "assets" / asset).exists(), asset)
        bundle = next(base.glob("static/ops_reports/assets/" + re.search(r"assets/(index-[\w-]+\.js)", page).group(1)))
        self.assertIn("/approval-history/", bundle.read_text(encoding="utf-8"))


class TeamsWebhookHelperTests(SimpleTestCase):
    """The link check, the message layout and the HTTP call, with no database and no real network."""
    GOOD_LINK = "https://contoso.webhook.office.com/webhookb2/secret-part"

    def test_real_teams_webhook_addresses_are_accepted(self):
        from .teams_alerts import validate_teams_webhook_url
        for good_link in [
            self.GOOD_LINK,
            "https://outlook.office.com/webhook/secret-part",
            "https://prod-12.southeastasia.logic.azure.com:443/workflows/abc/triggers/manual/paths/invoke?sig=secret",
            "https://default1234.5f.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/abc",
            "",  # no link yet is allowed: it means "not set up"
        ]:
            validate_teams_webhook_url(good_link)

    def test_other_addresses_are_refused(self):
        from django.core.exceptions import ValidationError
        from .teams_alerts import validate_teams_webhook_url
        for bad_link in [
            "http://contoso.webhook.office.com/webhookb2/x",              # not https
            "https://evil.example.com/webhook",                          # another website
            "https://evilwebhook.office.com/x",                          # looks similar, is not a subdomain
            "https://contoso.webhook.office.com.evil.example.com/x",     # Teams name used as a prefix
            "https://user:pass@contoso.webhook.office.com/x",            # hides another login in the link
            "https://127.0.0.1/x", "https://localhost/x", "https://169.254.169.254/latest/meta-data",
            "https://contoso.webhook.office.com:notaport/x",
            "not a link",
        ]:
            with self.subTest(bad_link=bad_link), self.assertRaises(ValidationError):
                validate_teams_webhook_url(bad_link)

    def test_masked_link_hides_the_secret_part(self):
        from .teams_alerts import mask_webhook_url
        masked = mask_webhook_url(self.GOOD_LINK + "?sig=hunter2")
        self.assertEqual(masked, "https://contoso.webhook.office.com/…")
        self.assertEqual(mask_webhook_url(""), "")

    def test_minimum_level_filters_alerts(self):
        from .teams_alerts import alerts_at_or_above
        alerts = [{"level": "info"}, {"level": "warn"}, {"level": "bad"}, {"level": "mystery"}]
        self.assertEqual([a["level"] for a in alerts_at_or_above(alerts, "bad")], ["bad"])
        self.assertEqual([a["level"] for a in alerts_at_or_above(alerts, "warn")], ["warn", "bad"])
        self.assertEqual(len(alerts_at_or_above(alerts, "info")), 4)

    def test_alert_message_is_one_adaptive_card_with_the_most_serious_first(self):
        from .teams_alerts import build_alert_message
        message = build_alert_message(
            [{"level": "info", "title": "Quiet", "detail": "fine"}, {"level": "bad", "title": "Urgent one", "detail": "act now"}],
            "2026-12-06", "https://portal.example.org/reports/alerts/")
        self.assertEqual(message["type"], "message")
        card = message["attachments"][0]["content"]
        self.assertEqual(message["attachments"][0]["contentType"], "application/vnd.microsoft.card.adaptive")
        texts = [block["text"] for block in card["body"]]
        self.assertIn("2 items need a look · data as of 2026-12-06", texts)
        self.assertLess(next(i for i, t in enumerate(texts) if "Urgent one" in t), next(i for i, t in enumerate(texts) if "Quiet" in t))
        self.assertEqual(card["actions"][0]["url"], "https://portal.example.org/reports/alerts/")

    def test_long_text_and_long_lists_are_cut_down(self):
        from .teams_alerts import MAX_ALERTS_PER_MESSAGE, MAX_TITLE_LENGTH, build_alert_message
        alerts = [{"level": "warn", "title": "T" * 1000, "detail": "d"} for _ in range(MAX_ALERTS_PER_MESSAGE + 10)]
        card = build_alert_message(alerts, "")["attachments"][0]["content"]
        alert_blocks = card["body"][2:]
        self.assertEqual(len(alert_blocks), MAX_ALERTS_PER_MESSAGE)
        self.assertLessEqual(len(alert_blocks[0]["text"].split("**")[1]), MAX_TITLE_LENGTH)

    def fake_opener(self, response=None, error=None):
        from unittest import mock
        opener = mock.Mock()
        if error is not None:
            opener.open.side_effect = error
        else:
            opener.open.return_value.__enter__ = lambda _self: response
            opener.open.return_value.__exit__ = lambda *_args: False
        return opener

    def test_post_succeeds_on_2xx_and_sends_json(self):
        from unittest import mock
        from .teams_alerts import post_to_teams
        opener = self.fake_opener(response=SimpleNamespace(status=202))
        with mock.patch("urllib.request.build_opener", return_value=opener):
            result = post_to_teams(self.GOOD_LINK, {"type": "message"})
        self.assertTrue(result.is_ok)
        sent_request = opener.open.call_args.args[0]
        self.assertEqual(sent_request.get_method(), "POST")
        self.assertEqual(sent_request.get_header("Content-type"), "application/json")
        self.assertEqual(sent_request.data, b'{"type": "message"}')

    def test_failures_are_reported_in_plain_words_without_the_link(self):
        import urllib.error
        from unittest import mock
        from .teams_alerts import post_to_teams
        link = self.GOOD_LINK
        for failure, expected_words in [
            (urllib.error.HTTPError(link, 404, "Not Found", {}, None), "refused the link"),
            (urllib.error.HTTPError(link, 429, "Too Many", {}, None), "limiting"),
            (urllib.error.HTTPError(link, 500, "Boom", {}, None), "status 500"),
            (urllib.error.HTTPError(link, 302, "Found", {}, None), "status 302"),
            (urllib.error.URLError("dns failure for " + link), "Could not reach Teams"),
            (TimeoutError("timed out"), "Could not reach Teams"),
        ]:
            with self.subTest(expected_words=expected_words), mock.patch("urllib.request.build_opener", return_value=self.fake_opener(error=failure)):
                result = post_to_teams(link, {})
                self.assertFalse(result.is_ok)
                self.assertIn(expected_words, result.message)
                self.assertNotIn("secret-part", result.message)

    def test_a_bad_link_is_never_called(self):
        from unittest import mock
        from .teams_alerts import post_to_teams
        with mock.patch("urllib.request.build_opener") as build_opener:
            result = post_to_teams("https://evil.example.com/x", {})
        self.assertFalse(result.is_ok)
        build_opener.assert_not_called()

    def test_redirects_are_not_followed(self):
        from .teams_alerts import _DoNotFollowRedirects
        self.assertIsNone(_DoNotFollowRedirects().redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/"))


class TeamsAlertApiTests(TestCase):
    """Only the System Admin manages the webhook; the link never comes back to the browser; sends follow the settings."""
    SETTINGS_URL = "/reports/api/alerts/teams/"
    TEST_URL = "/reports/api/alerts/teams/test/"
    SEND_URL = "/reports/api/alerts/teams/send/"
    GOOD_LINK = "https://contoso.webhook.office.com/webhookb2/secret-part"
    SEND_TARGET = "ops_reports.teams_alert_views.post_to_teams"

    def setUp(self):
        from cashier.models import Campus
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.system_admin = get_user_model().objects.create_user(email="sysadmin@example.org", password="x", type="ADMIN", campus_id=1)
        self.client.force_login(self.system_admin)

    def post_json(self, url, payload):
        import json
        return self.client.post(url, data=json.dumps(payload), content_type="application/json")

    def save_settings(self, **fields):
        response = self.post_json(self.SETTINGS_URL, fields)
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def alerts_payload(self):
        return {"data_date": "2026-12-06", "alerts": [
            {"id": "a", "level": "bad", "title": "Urgent one", "detail": "act now"},
            {"id": "b", "level": "warn", "title": "Look at this", "detail": "soon"},
            {"id": "c", "level": "info", "title": "Just so you know", "detail": "fyi"},
        ]}

    def test_requires_login_and_system_admin(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.SETTINGS_URL).status_code, 302)
        for index, user_type in enumerate(["PTR", "FI", "ACNT", "MGMT", "LE"]):
            self.client.force_login(get_user_model().objects.create_user(email=f"other{index}@example.org", password="x", type=user_type, campus_id=1))
            for url in (self.SETTINGS_URL, self.TEST_URL, self.SEND_URL):
                response = self.client.post(url, data="{}", content_type="application/json") if url != self.SETTINGS_URL else self.client.get(url)
                self.assertEqual(response.status_code, 403, (user_type, url))

    def test_superuser_is_allowed(self):
        self.client.force_login(get_user_model().objects.create_superuser(email="root@example.org", password="x", type="MGMT", campus_id=1))
        self.assertEqual(self.client.get(self.SETTINGS_URL).status_code, 200)

    def test_starts_off_and_empty(self):
        body = self.client.get(self.SETTINGS_URL).json()
        self.assertFalse(body["is_enabled"])
        self.assertFalse(body["is_configured"])
        self.assertEqual(body["minimum_level"], "warn")
        self.assertEqual([level["code"] for level in body["levels"]], ["info", "warn", "bad"])

    def test_saved_link_is_stored_but_never_sent_back(self):
        body = self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True, minimum_level="bad")
        self.assertTrue(body["is_enabled"] and body["is_configured"])
        self.assertEqual(body["minimum_level"], "bad")
        self.assertEqual(body["webhook_preview"], "https://contoso.webhook.office.com/…")
        self.assertNotIn("secret-part", self.client.get(self.SETTINGS_URL).content.decode())
        from .models import TeamsAlertSetting
        stored = TeamsAlertSetting.current()
        self.assertEqual(stored.webhook_url, self.GOOD_LINK)
        self.assertEqual(stored.updated_by, self.system_admin)

    def test_changing_one_setting_keeps_the_others(self):
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True)
        body = self.save_settings(minimum_level="info")
        self.assertTrue(body["is_enabled"])
        self.assertTrue(body["is_configured"])
        self.assertEqual(body["minimum_level"], "info")

    def test_bad_input_is_refused_and_changes_nothing(self):
        from .models import TeamsAlertSetting
        for payload in [
            {"webhook_url": "https://evil.example.com/x"},
            {"webhook_url": "http://contoso.webhook.office.com/x"},
            {"minimum_level": "loud"},
            {"is_enabled": True},                       # no link saved yet
            {"is_enabled": "yes", "webhook_url": self.GOOD_LINK},
        ]:
            with self.subTest(payload=payload):
                self.assertEqual(self.post_json(self.SETTINGS_URL, payload).status_code, 400)
        self.assertFalse(TeamsAlertSetting.current().is_configured)
        self.assertEqual(self.client.post(self.SETTINGS_URL, data="not json", content_type="application/json").status_code, 400)

    def test_clearing_the_link_needs_alerts_turned_off(self):
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True)
        self.assertEqual(self.post_json(self.SETTINGS_URL, {"webhook_url": ""}).status_code, 400)
        body = self.save_settings(webhook_url="", is_enabled=False)
        self.assertFalse(body["is_configured"])

    def test_test_message_needs_a_saved_link_then_posts_and_records_the_result(self):
        from unittest import mock
        from .teams_alerts import SendResult
        self.assertEqual(self.post_json(self.TEST_URL, {}).status_code, 400)
        self.save_settings(webhook_url=self.GOOD_LINK)  # a test works while alerts are still off
        with mock.patch(self.SEND_TARGET, return_value=SendResult(True, "Sent to Teams.")) as send:
            response = self.post_json(self.TEST_URL, {})
        self.assertEqual(response.status_code, 200)
        link_sent_to, message_sent = send.call_args.args
        self.assertEqual(link_sent_to, self.GOOD_LINK)
        self.assertIn("test message", message_sent["attachments"][0]["content"]["body"][0]["text"])
        body = response.json()
        self.assertEqual(body["settings"]["last_result"], "Sent to Teams.")
        self.assertTrue(body["settings"]["last_sent_at"])

    def test_a_failed_send_answers_502_and_remembers_the_reason(self):
        from unittest import mock
        from .teams_alerts import SendResult
        self.save_settings(webhook_url=self.GOOD_LINK)
        with mock.patch(self.SEND_TARGET, return_value=SendResult(False, "Teams refused the link.")):
            response = self.post_json(self.TEST_URL, {})
        self.assertEqual(response.status_code, 502)
        self.assertFalse(response.json()["ok"])
        body = self.client.get(self.SETTINGS_URL).json()
        self.assertEqual(body["last_result"], "Teams refused the link.")
        self.assertEqual(body["last_sent_at"], "")

    def test_sending_alerts_needs_teams_alerts_turned_on(self):
        from unittest import mock
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=False)
        with mock.patch(self.SEND_TARGET) as send:
            self.assertEqual(self.post_json(self.SEND_URL, self.alerts_payload()).status_code, 400)
        send.assert_not_called()

    def test_only_alerts_at_or_above_the_minimum_level_are_sent(self):
        from unittest import mock
        from .teams_alerts import SendResult
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True, minimum_level="warn")
        with mock.patch(self.SEND_TARGET, return_value=SendResult(True, "Sent to Teams.")) as send:
            response = self.post_json(self.SEND_URL, self.alerts_payload())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sent"], 2)
        texts = [block["text"] for block in send.call_args.args[1]["attachments"][0]["content"]["body"]]
        self.assertTrue(any("Urgent one" in text for text in texts))
        self.assertTrue(any("Look at this" in text for text in texts))
        self.assertFalse(any("Just so you know" in text for text in texts))

    def test_nothing_is_posted_when_no_alert_reaches_the_level(self):
        from unittest import mock
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True, minimum_level="bad")
        payload = {"alerts": [{"level": "info", "title": "Quiet", "detail": ""}]}
        with mock.patch(self.SEND_TARGET) as send:
            response = self.post_json(self.SEND_URL, payload)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["sent"], 0)
        send.assert_not_called()

    def test_malformed_alert_lists_are_refused(self):
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True)
        for payload in [{}, {"alerts": "nope"}, {"alerts": ["nope"]}, {"alerts": None}]:
            with self.subTest(payload=payload):
                self.assertEqual(self.post_json(self.SEND_URL, payload).status_code, 400)

    def test_failed_alert_send_reports_zero_sent(self):
        from unittest import mock
        from .teams_alerts import SendResult
        self.save_settings(webhook_url=self.GOOD_LINK, is_enabled=True, minimum_level="info")
        with mock.patch(self.SEND_TARGET, return_value=SendResult(False, "Could not reach Teams.")):
            response = self.post_json(self.SEND_URL, self.alerts_payload())
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["sent"], 0)

    def test_django_admin_page_rejects_a_link_that_is_not_teams(self):
        from .models import TeamsAlertSetting
        TeamsAlertSetting.current()
        self.client.force_login(get_user_model().objects.create_superuser(email="root2@example.org", password="x", type="ADMIN", campus_id=1))
        change_url = f"/admin/ops_reports/teamsalertsetting/{TeamsAlertSetting.SINGLE_ROW_ID}/change/"
        refused = self.client.post(change_url, {"webhook_url": "https://evil.example.com/x", "minimum_level": "warn"})
        self.assertEqual(refused.status_code, 200)  # form shown again with the error
        self.assertIn("Microsoft Teams webhook", refused.content.decode())
        accepted = self.client.post(change_url, {"webhook_url": self.GOOD_LINK, "minimum_level": "bad", "is_enabled": "on"})
        self.assertEqual(accepted.status_code, 302)
        stored = TeamsAlertSetting.current()
        self.assertEqual((stored.webhook_url, stored.minimum_level, stored.is_enabled), (self.GOOD_LINK, "bad", True))

    def test_missing_table_answers_503_not_a_server_error(self):
        """Until migration 0003 is run the page must say so, not crash (the same rule as the other dashboard tables)."""
        from unittest import mock
        from django.db import OperationalError
        from .models import TeamsAlertSetting
        with mock.patch.object(TeamsAlertSetting, "current", side_effect=OperationalError("no such table")):
            for url in (self.SETTINGS_URL, self.TEST_URL, self.SEND_URL):
                response = self.client.get(url) if url == self.SETTINGS_URL else self.post_json(url, {})
                self.assertEqual(response.status_code, 503, url)
                self.assertIn("python manage.py migrate", response.json()["error"])
