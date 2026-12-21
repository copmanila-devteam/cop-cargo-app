"""Release 1.21: reports-first landing, user permissions, password re-confirmation, managed lists, issue reports, alert emails, hourly backups."""
import json
import os
import tempfile
import time
from datetime import timedelta
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from types import SimpleNamespace

from django.test import TestCase, override_settings
from django.utils import timezone

from cashier.models import Campus, Cashier, City, Matrix, Vehicle

from . import scheduler
from .alert_feed import build_server_alerts, deliver_alerts
from .models import AlertDelivery, Issue, NotificationPreference, RolePermission, UserPermission
from .permissions import has_permission
from .reauth import REAUTH_SESSION_KEY


def make_user(email, type_, campus_id=1, **extra):
    return get_user_model().objects.create_user(email=email, password="correct-horse", type=type_, campus_id=campus_id, **extra)


def post_json(client, url, payload, method="post"):
    return getattr(client, method)(url, data=json.dumps(payload), content_type="application/json")


class BaseCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        Campus.objects.get_or_create(id=2, defaults={"name": "Campus South"})

    def unlock(self):
        session = self.client.session
        session[REAUTH_SESSION_KEY] = timezone.now().timestamp()
        session.save()


class LandingRedirectTests(BaseCase):
    def test_every_role_but_leader_leaves_the_root_page_for_the_reports(self):
        for type_, target in (("PTR", "/reports/records/"), ("FI", "/reports/records/"), ("ACNT", "/reports/"), ("ADMIN", "/reports/"), ("MGMT", "/reports/")):
            with self.subTest(type_):
                self.client.force_login(make_user(f"{type_.lower()}@x.org", type_))
                response = self.client.get("/")
                self.assertEqual((response.status_code, response["Location"]), (302, target))

    def test_leader_goes_to_the_trip_page(self):
        self.client.force_login(make_user("le@x.org", "LE"))
        self.assertEqual(self.client.get("/")["Location"], "/trip")

    def test_cashier_can_still_open_the_classic_page(self):
        self.client.force_login(make_user("fi@x.org", "FI"))
        self.assertEqual(self.client.get("/?classic=1").status_code, 200)

    def test_cashier_classic_data_calls_are_not_redirected(self):
        self.client.force_login(make_user("fi@x.org", "FI"))
        response = self.client.get("/fetch_vouchers/", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)

    def test_footer_shows_version_and_links(self):
        self.client.force_login(make_user("fi@x.org", "FI"))
        page = self.client.get("/?classic=1").content.decode()
        self.assertIn("Raise a Ticket to IT", page)  # 1.24.30: staff raise a ticket; only Leaders report an issue
        self.assertIn("Release notes", page)
        self.assertIn("View reports", page)

    def test_leader_footer_has_no_reports_link(self):
        self.client.force_login(make_user("le@x.org", "LE", is_active_leader=True))
        # Release 1.24.1: a Leader reports a problem inside CarGO; every other role still goes to the IT request form.
        self.assertEqual(self.client.get("/report-issue/").status_code, 200)
        page = self.client.get("/trip", follow=True).content.decode()
        self.assertIn("Report an issue", page)
        self.assertNotIn("View reports", page)


class PermissionTests(BaseCase):
    def test_defaults_match_the_old_behaviour(self):
        pastor, cashier, leader = make_user("p@x.org", "PTR"), make_user("c@x.org", "FI"), make_user("l@x.org", "LE")
        self.assertTrue(has_permission(pastor, "approve_bookings"))
        self.assertFalse(has_permission(cashier, "approve_bookings"))
        self.assertTrue(has_permission(cashier, "release_vouchers"))
        self.assertFalse(has_permission(leader, "release_vouchers"))

    def test_role_change_beats_default_and_person_change_beats_role(self):
        cashier = make_user("c@x.org", "FI")
        RolePermission.objects.create(role="FI", permission="approve_bookings", allowed=True)
        self.assertTrue(has_permission(cashier, "approve_bookings"))
        UserPermission.objects.create(user=cashier, permission="approve_bookings", allowed=False)
        self.assertFalse(has_permission(cashier, "approve_bookings"))

    def test_superuser_always_has_system_permissions_but_not_approvals(self):
        root = get_user_model().objects.create_superuser(email="root@x.org", password="x", campus_id=1)
        self.assertTrue(has_permission(root, "manage_users"))
        self.assertFalse(has_permission(root, "approve_bookings"))

    def test_granting_cashier_the_approve_permission_lets_the_approval_view_through(self):
        cashier = make_user("c@x.org", "FI")
        self.client.force_login(cashier)
        self.assertEqual(self.client.post("/1/approve/").status_code, 403)
        UserPermission.objects.create(user=cashier, permission="approve_bookings", allowed=True)
        self.assertNotEqual(self.client.post("/1/approve/").status_code, 403)

    def test_pastor_without_permission_cannot_approve_accounts(self):
        pastor = make_user("p@x.org", "PTR")
        RolePermission.objects.create(role="PTR", permission="approve_accounts", allowed=False)
        self.client.force_login(pastor)
        self.assertEqual(self.client.post("/leader/1/approve/").status_code, 403)
        self.assertEqual(self.client.get("/leaders/api/list/").status_code, 403)


class ReauthTests(BaseCase):
    def test_critical_pages_ask_for_the_password_first(self):
        self.client.force_login(make_user("a@x.org", "ADMIN"))
        for url in ("/reports/api/permissions/", "/reports/api/manage/", "/reports/api/manage/campuses/"):
            with self.subTest(url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 403)
                self.assertTrue(response.json()["reauth_required"])

    def test_right_password_unlocks_wrong_password_does_not(self):
        self.client.force_login(make_user("a@x.org", "ADMIN"))
        self.assertEqual(post_json(self.client, "/reports/api/reauth/", {"password": "nope"}).status_code, 400)
        self.assertEqual(post_json(self.client, "/reports/api/reauth/", {"password": "correct-horse"}).status_code, 200)
        self.assertEqual(self.client.get("/reports/api/manage/").status_code, 200)

    def test_five_wrong_passwords_lock_the_attempts(self):
        self.client.force_login(make_user("a@x.org", "ADMIN"))
        from django.core.cache import cache
        cache.clear()
        for _ in range(5):
            post_json(self.client, "/reports/api/reauth/", {"password": "bad"})
        self.assertEqual(post_json(self.client, "/reports/api/reauth/", {"password": "correct-horse"}).status_code, 429)
        cache.clear()

    def test_unlock_runs_out(self):
        self.client.force_login(make_user("a@x.org", "ADMIN"))
        session = self.client.session
        session[REAUTH_SESSION_KEY] = timezone.now().timestamp() - 16 * 60
        session.save()
        self.assertEqual(self.client.get("/reports/api/manage/").status_code, 403)


class PermissionMatrixApiTests(BaseCase):
    def setUp(self):
        self.admin = make_user("a@x.org", "ADMIN")
        self.client.force_login(self.admin)
        self.unlock()

    def test_matrix_lists_roles_permissions_and_people(self):
        body = self.client.get("/reports/api/permissions/").json()
        self.assertIn("approve_bookings", {p["code"] for p in body["permissions"]})
        self.assertIn("PTR", {r["code"] for r in body["roles"]})
        self.assertEqual(body["people"][0]["email"], "a@x.org")

    def test_change_a_role_and_a_person(self):
        cashier = make_user("c@x.org", "FI")
        self.assertEqual(post_json(self.client, "/reports/api/permissions/", {"role": "FI", "permission": "approve_bookings", "allowed": True}).status_code, 200)
        self.assertTrue(has_permission(cashier, "approve_bookings"))
        self.assertEqual(post_json(self.client, "/reports/api/permissions/", {"user_id": cashier.pk, "permission": "approve_bookings", "allowed": False}).status_code, 200)
        self.assertFalse(has_permission(cashier, "approve_bookings"))
        post_json(self.client, "/reports/api/permissions/", {"user_id": cashier.pk, "permission": "approve_bookings", "allowed": None})
        self.assertTrue(has_permission(cashier, "approve_bookings"))  # back to the role setting

    def test_cannot_remove_own_access(self):
        response = post_json(self.client, "/reports/api/permissions/", {"user_id": self.admin.pk, "permission": "manage_users", "allowed": False})
        self.assertEqual(response.status_code, 400)

    def test_unknown_permission_and_role_are_refused(self):
        self.assertEqual(post_json(self.client, "/reports/api/permissions/", {"role": "FI", "permission": "nope", "allowed": True}).status_code, 400)
        self.assertEqual(post_json(self.client, "/reports/api/permissions/", {"role": "ZZ", "permission": "approve_bookings", "allowed": True}).status_code, 400)

    def test_a_cashier_cannot_open_the_matrix(self):
        self.client.force_login(make_user("c@x.org", "FI"))
        self.unlock()
        self.assertEqual(self.client.get("/reports/api/permissions/").status_code, 403)


class ManageDataTests(BaseCase):
    def setUp(self):
        self.admin = make_user("a@x.org", "ADMIN")
        self.client.force_login(self.admin)
        self.unlock()

    def test_add_edit_and_delete_a_campus(self):
        created = post_json(self.client, "/reports/api/manage/campuses/", {"name": "Campus East"})
        self.assertEqual(created.status_code, 201)
        row_id = created.json()["row"]["id"]
        edited = post_json(self.client, f"/reports/api/manage/campuses/{row_id}/", {"name": "Campus Far East"}, method="patch")
        self.assertEqual(edited.json()["row"]["values"]["name"], "Campus Far East")
        # 1.24.15: every delete asks for the password again.
        self.assertEqual(self.client.delete(f"/reports/api/manage/campuses/{row_id}/").status_code, 400)
        self.assertEqual(post_json(self.client, f"/reports/api/manage/campuses/{row_id}/", {"password": "correct-horse"}, method="delete").status_code, 200)
        self.assertFalse(Campus.objects.filter(pk=row_id).exists())

    def test_a_row_that_is_in_use_cannot_be_deleted(self):
        vehicle = Vehicle.objects.create(name="Van", peso_price=100)
        Matrix.objects.create(campus_id=1, vehicle=vehicle, peso_price=100)
        response = self.client.delete(f"/reports/api/manage/vehicles/{vehicle.pk}/")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Vehicle.objects.filter(pk=vehicle.pk).exists())

    def test_invalid_input_gives_a_readable_error(self):
        response = post_json(self.client, "/reports/api/manage/vehicles/", {"name": "Bus", "peso_price": "abc"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_users_are_created_with_a_password_and_never_deleted(self):
        created = post_json(self.client, "/reports/api/manage/users/", {"email": "new@x.org", "first_name": "N", "last_name": "U", "type": "PTR", "campus": 1, "go_group_id": 5001, "is_active": True, "is_active_leader": False, "password": "longenough1"})
        self.assertEqual(created.status_code, 201, created.content)
        new_user = get_user_model().objects.get(email="new@x.org")
        self.assertTrue(new_user.check_password("longenough1"))
        self.assertNotIn("password", json.dumps(created.json()))
        self.assertEqual(self.client.delete(f"/reports/api/manage/users/{new_user.pk}/").status_code, 400)
        short = post_json(self.client, "/reports/api/manage/users/", {"email": "n2@x.org", "type": "PTR", "campus": 1, "go_group_id": 5002, "is_active": True, "password": "short"})
        self.assertEqual(short.status_code, 400)

    def test_cannot_deactivate_yourself(self):
        response = post_json(self.client, f"/reports/api/manage/users/{self.admin.pk}/", {"is_active": False}, method="patch")
        self.assertEqual(response.status_code, 400)

    def test_edit_a_user_keeps_unsent_fields(self):
        other = make_user("o@x.org", "PTR", go_group_id=7001)
        response = post_json(self.client, f"/reports/api/manage/users/{other.pk}/", {"first_name": "Zed"}, method="patch")
        self.assertEqual(response.status_code, 200, response.content)
        other.refresh_from_db()
        self.assertEqual((other.first_name, other.type, other.is_active), ("Zed", "PTR", True))

    def test_pastor_cannot_manage_data(self):
        self.client.force_login(make_user("p@x.org", "PTR"))
        self.unlock()
        self.assertEqual(self.client.get("/reports/api/manage/campuses/").status_code, 403)
        self.assertEqual(self.client.get("/reports/api/manage/").json()["tables"], [])

    def test_fares_are_limited_to_the_persons_campus(self):
        city, vehicle = City.objects.create(name="Town"), Vehicle.objects.create(name="Van", peso_price=1)
        own, other = Matrix.objects.create(city=city, campus_id=2, vehicle=vehicle, peso_price=10), Matrix.objects.create(city=city, campus_id=1, vehicle=vehicle, peso_price=20)
        RolePermission.objects.create(role="PTR", permission="edit_fares", allowed=True)
        pastor = make_user("p@x.org", "PTR", campus_id=2)
        self.client.force_login(pastor)
        self.unlock()
        listed = {row["id"] for row in self.client.get("/reports/api/manage/fares/").json()["rows"]}
        self.assertEqual(listed, {own.pk})
        self.assertEqual(post_json(self.client, f"/reports/api/manage/fares/{own.pk}/", {"peso_price": "15.00"}, method="patch").status_code, 200)
        self.assertEqual(post_json(self.client, f"/reports/api/manage/fares/{other.pk}/", {"peso_price": "1.00"}, method="patch").status_code, 404)
        moved = post_json(self.client, f"/reports/api/manage/fares/{own.pk}/", {"campus": 1}, method="patch")
        self.assertEqual(moved.status_code, 403)


class ReportIssueTests(BaseCase):
    def test_every_role_can_report_and_sees_only_their_own(self):
        pastor, leader = make_user("p@x.org", "PTR"), make_user("l@x.org", "LE")
        self.client.force_login(leader)
        sent = post_json(self.client, "/reports/api/issues/report/", {"category": "A page shows an error", "subject": "Trip page", "message": "It shows a red box", "page": "/trip/"})
        self.assertEqual(sent.status_code, 201)
        issue = Issue.objects.get()
        self.assertTrue(issue.subject.startswith("[A page shows an error]"))
        self.assertIn("It shows a red box", issue.messages.first().body)
        self.client.force_login(pastor)
        self.assertEqual(self.client.get("/reports/api/issues/report/").json()["issues"], [])

    def test_report_needs_a_title_and_a_description(self):
        self.client.force_login(make_user("p@x.org", "PTR"))
        self.assertEqual(post_json(self.client, "/reports/api/issues/report/", {"subject": "", "message": "x"}).status_code, 400)
        self.assertEqual(post_json(self.client, "/reports/api/issues/report/", {"subject": "x", "message": ""}).status_code, 400)

    def test_system_admin_receives_but_pastor_cannot_read_the_list(self):
        self.client.force_login(make_user("l@x.org", "LE"))
        post_json(self.client, "/reports/api/issues/report/", {"subject": "A", "message": "B"})
        self.client.force_login(make_user("p@x.org", "PTR"))
        self.assertEqual(self.client.get("/reports/api/issues/").status_code, 403)
        self.client.force_login(make_user("a@x.org", "ADMIN"))
        self.assertEqual(len(self.client.get("/reports/api/issues/").json()["issues"]), 1)

    def test_login_required(self):
        self.assertEqual(self.client.get("/reports/api/issues/report/").status_code, 302)


class AlertFeedTests(BaseCase):
    def setUp(self):
        super().setUp()
        # Alert emails are recorded here instead of going through Django's mail backend, so the tests do not depend on the machine's mail setup.
        self.sent_emails = []
        recorder = mock.patch("ops_reports.alert_feed.send_notification_email", side_effect=self.record_email)
        recorder.start()
        self.addCleanup(recorder.stop)

    def record_email(self, subject, text, recipients, html_body=None):
        self.sent_emails.append(SimpleNamespace(subject=subject, body=text, to=list(recipients)))
        return True

    def pending_trip(self, campus_id=1, days_ago=0):
        from cashier.models import Vehicle
        return Cashier.objects.create(leader=make_user(f"le{Cashier.objects.count()}@x.org", "LE", campus_id=campus_id), campus_id=campus_id, date=timezone.localdate() - timedelta(days=days_ago), vehicle=Vehicle.objects.create(name="v", peso_price=1)) if False else None

    def test_server_alerts_are_empty_without_pending_work(self):
        self.assertEqual(build_server_alerts(), [])

    def test_pending_account_and_open_issue_become_alerts(self):
        make_user("le@x.org", "LE", campus_id=2, is_active_leader=False)
        Issue.objects.create(subject="Broken")
        ids = {alert["id"] for alert in build_server_alerts()}
        self.assertEqual(ids, {"account_approvals:South", "issues:open"})

    def test_opted_in_pastor_gets_one_email_for_their_campus_only(self):
        make_user("le@x.org", "LE", campus_id=2)
        make_user("le2@x.org", "LE", campus_id=1)
        south_pastor = make_user("south@x.org", "PTR", campus_id=2)
        main_pastor = make_user("main@x.org", "PTR", campus_id=1)
        silent_pastor = make_user("quiet@x.org", "PTR", campus_id=2)
        for person in (south_pastor, main_pastor):
            NotificationPreference.objects.create(user=person, email_enabled=True)
        NotificationPreference.objects.create(user=silent_pastor, email_enabled=False)
        first = deliver_alerts()
        self.assertEqual(first["emails"], 2)
        bodies = {tuple(m.to): m.body for m in self.sent_emails}
        self.assertIn("at South", bodies[("south@x.org",)])
        self.assertNotIn("at Main", bodies[("south@x.org",)])
        self.assertIn("at Main", bodies[("main@x.org",)])
        self.assertNotIn(("quiet@x.org",), bodies)
        self.assertEqual(deliver_alerts()["emails"], 0)  # the same alerts are not sent twice
        self.assertEqual(len(self.sent_emails), 2)

    def test_category_and_level_choices_are_respected(self):
        make_user("le@x.org", "LE", campus_id=1)
        Issue.objects.create(subject="Broken")
        admin = make_user("a@x.org", "ADMIN")
        NotificationPreference.objects.create(user=admin, email_enabled=True, categories=["issues"], minimum_level="warn")
        self.assertEqual(deliver_alerts()["emails"], 0)  # the issue alert is only "info"
        NotificationPreference.objects.filter(user=admin).update(minimum_level="info")
        self.assertEqual(deliver_alerts()["emails"], 1)
        self.assertNotIn("leader account", self.sent_emails[0].body)

    def test_failed_send_is_retried_next_time(self):
        make_user("le@x.org", "LE", campus_id=1)
        pastor = make_user("main@x.org", "PTR", campus_id=1)
        NotificationPreference.objects.create(user=pastor, email_enabled=True)
        with mock.patch("ops_reports.alert_feed.send_notification_email", return_value=False):
            self.assertEqual(deliver_alerts()["emails"], 0)
        self.assertEqual(AlertDelivery.objects.count(), 0)
        self.assertEqual(deliver_alerts()["emails"], 1)

    def test_preferences_api_round_trip_and_validation(self):
        pastor = make_user("p@x.org", "PTR")
        self.client.force_login(pastor)
        saved = post_json(self.client, "/reports/api/notifications/", {"email_enabled": True, "categories": ["trip_approvals"], "campuses": ["Main"], "minimum_level": "warn"})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(self.client.get("/reports/api/notifications/").json()["categories"], ["trip_approvals"])
        self.assertEqual(post_json(self.client, "/reports/api/notifications/", {"categories": ["nope"]}).status_code, 400)
        self.assertEqual(post_json(self.client, "/reports/api/notifications/", {"campuses": ["Moon"]}).status_code, 400)
        self.assertEqual(post_json(self.client, "/reports/api/notifications/", {"minimum_level": "loud"}).status_code, 400)

    def test_updates_api_is_scoped_and_cheap(self):
        self.client.force_login(make_user("p@x.org", "PTR", campus_id=2))
        body = self.client.get("/reports/api/updates/").json()
        self.assertEqual(set(body), {"latest_trip_id", "latest_trip_at", "trips_today", "pending_trips"})


class HourlyBackupTests(TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        patcher = mock.patch.object(scheduler, "BACKUP_FOLDER", self.folder)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_backup_file(self, name, age_seconds):
        path = self.folder / name
        path.write_bytes(b"x")
        stamp = time.time() - age_seconds
        os.utime(path, (stamp, stamp))
        return path

    def test_due_when_there_is_no_automatic_backup(self):
        self.assertTrue(scheduler.backup_is_due())

    @override_settings(BACKUP_INTERVAL_MINUTES=60)
    def test_not_due_within_the_hour_and_due_after_it(self):
        self.make_backup_file("db.hourly.20261215-100000.sqlite3", 30 * 60)
        self.assertFalse(scheduler.backup_is_due())
        self.make_backup_file("db.hourly.20261215-090000.sqlite3", 0)
        os.utime(self.folder / "db.hourly.20261215-100000.sqlite3", (time.time() - 61 * 60,) * 2)
        os.utime(self.folder / "db.hourly.20261215-090000.sqlite3", (time.time() - 62 * 60,) * 2)
        self.assertTrue(scheduler.backup_is_due())

    @override_settings(BACKUP_KEEP_HOURLY=2)
    def test_only_the_newest_automatic_backups_are_kept_and_manual_ones_stay(self):
        for index in range(4):
            self.make_backup_file(f"db.hourly.2026121510000{index}.sqlite3", (4 - index) * 3600)
        manual = self.make_backup_file("db.manual.20261201-000000.sqlite3", 99 * 3600)
        scheduler.prune_automatic_backups()
        kept = sorted(path.name for path in self.folder.glob("db.hourly.*"))
        self.assertEqual(kept, ["db.hourly.20261215100002.sqlite3", "db.hourly.20261215100003.sqlite3"])
        self.assertTrue(manual.exists())

    def test_a_held_lock_stops_a_second_backup(self):
        (self.folder / scheduler.LOCK_FILE_NAME).write_text("busy")
        with mock.patch.object(scheduler, "make_database_backup") as backup:
            self.assertIsNone(scheduler.run_backup_if_due())
            backup.assert_not_called()

    def test_a_due_backup_is_made_recorded_and_the_lock_is_released(self):
        def fake_backup(kind):
            path = self.folder / f"db.{kind}.20261215-110000.sqlite3"
            path.write_bytes(b"data")
            return path
        with mock.patch.object(scheduler, "make_database_backup", side_effect=fake_backup), \
             mock.patch.object(scheduler, "record_backup_file") as record, mock.patch.object(scheduler, "sync_backup_records"):
            made = scheduler.run_backup_if_due()
        self.assertEqual(made.name, "db.hourly.20261215-110000.sqlite3")
        record.assert_called_once()
        self.assertFalse((self.folder / scheduler.LOCK_FILE_NAME).exists())


class ViewerAndPagesTests(BaseCase):
    def test_viewer_lists_what_the_person_may_do(self):
        self.client.force_login(make_user("p@x.org", "PTR"))
        viewer = self.client.get("/reports/api/records/").json()["viewer"]
        self.assertIn("approve_bookings", viewer["permissions"])
        self.assertNotIn("manage_data", viewer["permissions"])

    def test_new_pages_open(self):
        self.client.force_login(make_user("a@x.org", "ADMIN"))
        for page in ("manage", "reportissue", "settings"):
            self.assertEqual(self.client.get(f"/reports/{page}/").status_code, 200, page)

    def test_audit_describes_the_new_actions(self):
        from .audit import record_audit
        admin = make_user("a@x.org", "ADMIN")
        record_audit("update_permission", "RolePermission", "FI", {"approve_bookings": None}, {"approve_bookings": True}, actor=admin)
        record_audit("create_data", "Campus", "9", None, {"label": "Campus East"}, actor=admin)
        self.client.force_login(admin)
        rows = self.client.get("/reports/api/audit/").json()["rows"]
        self.assertTrue({"Changed a permission", "Added a list entry"} <= {row["action"] for row in rows})
        for row in rows:
            self.assertTrue(row["record"])
