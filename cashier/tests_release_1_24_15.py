"""Release 1.24.15: System Admin can delete any record in Manage data, with a password confirmation."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Campus, Cashier, Matrix, RemarksList, Vehicle, Voucher
from cashier.release_notes_data import RELEASES
from ops_reports.manage_views import TABLES, delete_refusal
from ops_reports.models import AuditLog
from ops_reports.reauth import MAX_WRONG_PASSWORDS

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
PASSWORD = "correct-horse-battery"
MANAGE_URL = "/reports/api/manage/"


def make_user(email, user_type, **extra_fields):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password=PASSWORD, type=user_type, campus=campus, **extra_fields)


class ManageDeleteTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.system_admin = make_user("sysadmin@example.org", "ADMIN", is_superuser=True, is_staff=True)
        self.operations_admin = make_user("ops@example.org", "ADMIN")
        self.pastor = make_user("pastor@example.org", "PTR")
        self.leader = make_user("leader@example.org", "LE", is_active_leader=True)
        self.trip = Cashier.objects.create(leader=self.leader, campus=self.pastor.campus, date=timezone.localdate(), time_arrived=timezone.now(), approved_by=self.pastor)
        Voucher.objects.create(voucher_code="ABC1234", cashier=self.trip)
        RemarksList.objects.create(cashier=self.trip, user=self.pastor, description="Checked.")
        self.sign_in(self.system_admin)

    def sign_in(self, user):
        """Signs in and confirms the password once, as the Manage data page does when it opens."""
        self.client.force_login(user)
        self.assertEqual(self.client.post("/reports/api/reauth/", json.dumps({"password": PASSWORD}), content_type="application/json").status_code, 200)

    def delete(self, table_key, row_id, **body):
        return self.client.delete(f"{MANAGE_URL}{table_key}/{row_id}/", json.dumps(body), content_type="application/json")

    def preview(self, table_key, row_id):
        return self.client.get(f"{MANAGE_URL}{table_key}/{row_id}/delete-preview/")


class TripsListTests(ManageDeleteTestCase):
    def test_only_the_system_admin_sees_trips_and_bookings(self):
        self.assertIn("trips", [table["key"] for table in self.client.get(MANAGE_URL).json()["tables"]])
        self.sign_in(self.operations_admin)
        self.assertNotIn("trips", [table["key"] for table in self.client.get(MANAGE_URL).json()["tables"]])
        self.assertEqual(self.client.get(f"{MANAGE_URL}trips/").status_code, 403)
        self.assertEqual(self.preview("trips", self.trip.id).status_code, 403)
        self.assertEqual(self.delete("trips", self.trip.id, password=PASSWORD, confirmed_related=2).status_code, 403)
        self.assertTrue(Cashier.objects.filter(pk=self.trip.pk).exists())

    def test_trips_can_be_looked_at_and_searched_but_not_added_or_changed(self):
        other_leader = make_user("maria@example.org", "LE", is_active_leader=True, first_name="Maria", last_name="Santos")
        other_trip = Cashier.objects.create(leader=other_leader, campus=self.pastor.campus, date="2026-11-01", time_arrived=timezone.now())
        listing = self.client.get(f"{MANAGE_URL}trips/").json()
        self.assertEqual((listing["can_change"], listing["can_delete"], listing["row_limit"], listing["total_rows"]), (False, True, 1000, 2))
        self.assertEqual([field["name"] for field in listing["fields"]], ["date", "leader", "campus", "vehicle", "approved_by", "rejected"])
        self.assertTrue(all(field["choices"] == [] for field in listing["fields"]))
        for search_text, expected_ids in (("santos", [other_trip.id]), ("2026-11-01", [other_trip.id]), (str(self.trip.id), [self.trip.id]), ("nobody-by-this-name", [])):
            found = self.client.get(f"{MANAGE_URL}trips/", {"search": search_text}).json()
            self.assertEqual([row["id"] for row in found["rows"]], expected_ids, search_text)
        self.assertEqual(self.client.post(f"{MANAGE_URL}trips/", json.dumps({"date": "2026-12-01"}), content_type="application/json").status_code, 400)
        self.assertEqual(self.client.patch(f"{MANAGE_URL}trips/{self.trip.id}/", json.dumps({"rejected": True}), content_type="application/json").status_code, 400)


class DeleteWithPasswordTests(ManageDeleteTestCase):
    def test_preview_lists_what_goes_with_a_trip(self):
        plan = self.preview("trips", self.trip.id).json()
        self.assertEqual((plan["can_delete"], plan["reason"], plan["related_total"]), (True, "", 2))
        self.assertEqual({record["name"]: record["count"] for record in plan["related"]}, {"Vouchers": 1, "Remarks": 1})

    def test_delete_needs_the_password_every_time(self):
        for body in ({}, {"password": ""}, {"password": "wrong-password"}, {"confirmed_related": 2}):
            self.assertEqual(self.delete("trips", self.trip.id, **body).status_code, 400, body)
        self.assertTrue(Cashier.objects.filter(pk=self.trip.pk).exists())
        self.assertEqual(Voucher.objects.count(), 1)

    def test_delete_needs_the_related_count_the_person_saw(self):
        for seen_count in (None, 0, 1, 3, "2"):
            response = self.delete("trips", self.trip.id, password=PASSWORD, **({} if seen_count is None else {"confirmed_related": seen_count}))
            self.assertEqual(response.status_code, 409, seen_count)
            self.assertEqual(response.json()["related_total"], 2)
        self.assertTrue(Cashier.objects.filter(pk=self.trip.pk).exists())

    def test_system_admin_deletes_a_trip_with_its_voucher_and_remarks(self):
        response = self.delete("trips", self.trip.id, password=PASSWORD, confirmed_related=2)
        self.assertEqual((response.status_code, response.json()), (200, {"ok": True, "deleted_related": 2}))
        self.assertEqual((Cashier.objects.count(), Voucher.objects.count(), RemarksList.objects.count()), (0, 0, 0))
        self.assertTrue(get_user_model().objects.filter(pk=self.leader.pk).exists())
        entry = AuditLog.objects.filter(action="delete_data", model="Cashier").get()
        self.assertEqual((entry.actor, entry.object_id, entry.old_value["deleted_with_it"]), (self.system_admin, str(self.trip.id), {"Vouchers": 1, "Remarks": 1}))

    def test_five_wrong_passwords_lock_deleting(self):
        for _attempt in range(MAX_WRONG_PASSWORDS):
            self.assertEqual(self.delete("trips", self.trip.id, password="wrong-password", confirmed_related=2).status_code, 400)
        self.assertEqual(self.delete("trips", self.trip.id, password=PASSWORD, confirmed_related=2).status_code, 429)
        self.assertTrue(Cashier.objects.filter(pk=self.trip.pk).exists())

    def test_a_row_nothing_uses_needs_only_the_password(self):
        campus = Campus.objects.create(name="Campus Unused")
        self.assertEqual(self.preview("campuses", campus.id).json()["related_total"], 0)
        self.assertEqual(self.delete("campuses", campus.id, password=PASSWORD).status_code, 200)
        self.assertFalse(Campus.objects.filter(pk=campus.pk).exists())


class DeleteAccountsTests(ManageDeleteTestCase):
    def test_system_admin_deletes_a_leader_account_and_sees_the_trips_that_go_with_it(self):
        plan = self.preview("users", self.leader.id).json()
        self.assertTrue(plan["can_delete"])
        related = {record["name"]: record["count"] for record in plan["related"]}
        self.assertEqual(related["Trips and bookings"], 1)
        self.assertEqual(related["Vouchers"], 1)
        response = self.delete("users", self.leader.id, password=PASSWORD, confirmed_related=plan["related_total"], confirm_text=self.leader.email)  # email typed since 1.24.45
        self.assertEqual(response.status_code, 200, response.content)
        self.assertFalse(get_user_model().objects.filter(pk=self.leader.pk).exists())
        self.assertEqual(Cashier.objects.count(), 0)

    def test_own_account_cannot_be_deleted(self):
        plan = self.preview("users", self.system_admin.id).json()
        self.assertEqual((plan["can_delete"], plan["reason"]), (False, "You cannot delete your own account."))
        self.assertEqual(self.delete("users", self.system_admin.id, password=PASSWORD, confirmed_related=plan["related_total"]).status_code, 400)
        self.assertTrue(get_user_model().objects.filter(pk=self.system_admin.pk).exists())

    def test_last_active_system_admin_cannot_be_deleted(self):
        second_admin = make_user("second@example.org", "ADMIN", is_superuser=True)
        self.assertEqual(delete_refusal(self.system_admin, TABLES["users"], second_admin, 0), "")
        get_user_model().objects.filter(pk=self.system_admin.pk).update(is_active=False)  # second_admin is now the only active one
        self.assertEqual(delete_refusal(self.system_admin, TABLES["users"], second_admin, 0), "This is the last System Admin account, so it cannot be deleted.")

    def test_other_roles_keep_the_old_rule(self):
        self.sign_in(self.operations_admin)
        self.assertEqual(self.client.get(f"{MANAGE_URL}users/").json()["can_delete"], False)
        account_plan = self.preview("users", self.leader.id).json()
        self.assertEqual((account_plan["can_delete"], account_plan["reason"]), (False, "Accounts are not deleted. Untick Active to switch one off."))
        self.assertEqual(self.delete("users", self.leader.id, password=PASSWORD, confirmed_related=account_plan["related_total"]).status_code, 400)
        vehicle = Vehicle.objects.create(name="Van", peso_price=100)
        Cashier.objects.filter(pk=self.trip.pk).update(vehicle=vehicle)
        Matrix.objects.create(campus_id=1, vehicle=vehicle, peso_price=100)
        in_use_plan = self.preview("vehicles", vehicle.id).json()
        self.assertFalse(in_use_plan["can_delete"])
        self.assertIn("so it cannot be deleted", in_use_plan["reason"])
        self.assertEqual(self.delete("vehicles", vehicle.id, password=PASSWORD, confirmed_related=in_use_plan["related_total"]).status_code, 400)
        self.assertTrue(Vehicle.objects.filter(pk=vehicle.pk).exists())
        self.assertTrue(get_user_model().objects.filter(pk=self.leader.pk).exists())

    def test_page_must_be_unlocked_before_any_delete(self):
        self.client.force_login(self.system_admin)
        session = self.client.session
        session.pop("ops_reauth_at", None)
        session.save()
        response = self.delete("trips", self.trip.id, password=PASSWORD, confirmed_related=2)
        self.assertEqual((response.status_code, response.json().get("reauth_required")), (403, True))
        self.assertTrue(Cashier.objects.filter(pk=self.trip.pk).exists())


class ManageDataPageTests(SimpleTestCase):
    def test_delete_window_shows_related_records_and_asks_for_the_password(self):
        page = "".join((FRONTEND_FOLDER / "src" / part).read_text(encoding="utf-8") for part in ("pages/ManageData.tsx", "components/DeleteDialog.tsx"))  # the window moved in 1.24.52
        for expected in ("function DeleteDialog(", 'type="password"', "Delete permanently", "will be deleted with it", "deleteManageRow(table.key, row.id, password, plan.related_total, typedConfirmText)", "Search every row"):
            self.assertIn(expected, page)
        self.assertNotIn("window.confirm", page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_16.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
