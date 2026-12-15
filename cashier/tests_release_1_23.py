"""Release 1.23.0: trip saved screen, field errors and the support error banner on the trip form."""
from datetime import date, datetime, time

from django.contrib.auth import get_user_model
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from cashier.models import Campus, Cashier, ServiceSchedule
from cashier.views import saved_trip_summary


class TripFormFeedbackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        cls.leader = get_user_model().objects.create_user(
            email="leader@example.org", password="correct-horse", type="LE", campus=cls.campus,
            first_name="Hope", last_name="Aquino")

    def test_summary_lists_the_stored_trip(self):
        schedule = ServiceSchedule.objects.create(campus=self.campus, days="SUN", time=time(10, 0))
        trip = Cashier.objects.create(
            leader=self.leader, campus=self.campus, date=date(2026, 12, 13), service_schedule=schedule,
            plate_num="ABC1234", subsidy_amount=1500, remarks="(LATE - 5 mins)",
            time_arrived=timezone.make_aware(datetime(2026, 12, 13, 9, 50)))
        summary = saved_trip_summary(trip, member_count=4, photo_count=2)
        self.assertEqual(summary["reference"], trip.pk)
        self.assertEqual(summary["leader"], "Hope Aquino")
        self.assertEqual(summary["schedule"], "Sunday 10:00 AM")
        self.assertEqual(summary["saved_at"], "Dec 13, 2026, 09:50 AM")
        self.assertEqual((summary["member_count"], summary["photo_count"]), (4, 2))
        self.assertEqual(summary["rental_rate"], "1,500.00")
        self.assertEqual(summary["remarks"], "(LATE - 5 mins)")

    def test_trip_history_lists_pending_trips_and_hides_the_voucher_until_released(self):
        from cashier.models import Voucher
        pastor = get_user_model().objects.create_user(
            email="pastor@example.org", password="correct-horse", type="ADMIN", campus=self.campus,
            first_name="Paul", last_name="Reyes")
        arrived = timezone.make_aware(datetime(2026, 12, 13, 9, 50))
        pending = Cashier.objects.create(leader=self.leader, campus=self.campus, date=date(2026, 12, 13), time_arrived=arrived)
        approved = Cashier.objects.create(leader=self.leader, campus=self.campus, date=date(2026, 12, 13), time_arrived=arrived, approved_by=pastor)
        released = Cashier.objects.create(leader=self.leader, campus=self.campus, date=date(2026, 12, 13), time_arrived=arrived, approved_by=pastor, completed=True)
        for trip in (approved, released):
            Voucher.objects.create(cashier=trip, voucher_code="ABC1234")
        self.client.force_login(self.leader)
        body = self.client.get(reverse("booking-history"), HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()
        rows = {row["reference"]: row for row in body["data_entries"]}
        self.assertEqual(body["status"], "success")
        self.assertEqual((rows[pending.pk]["status"], rows[pending.pk]["pastor_approver"], rows[pending.pk]["voucher_code"]), ("pending", "", ""))
        self.assertEqual((rows[approved.pk]["status"], rows[approved.pk]["pastor_approver"], rows[approved.pk]["voucher_code"]), ("approved", "Paul Reyes", ""))
        self.assertEqual((rows[released.pk]["status"], rows[released.pk]["cashier_released"], rows[released.pk]["voucher_code"]), ("released", True, "ABC1234"))

    def test_confirmation_opens_for_own_trip_only(self):
        arrived = timezone.make_aware(datetime(2026, 12, 13, 9, 50))
        own_trip = Cashier.objects.create(leader=self.leader, campus=self.campus, date=date(2026, 12, 13), time_arrived=arrived, plate_num="ABC1234")
        other_leader = get_user_model().objects.create_user(email="other@example.org", password="correct-horse", type="LE", campus=self.campus)
        other_trip = Cashier.objects.create(leader=other_leader, campus=self.campus, date=date(2026, 12, 13), time_arrived=arrived)
        self.client.force_login(self.leader)
        page = self.client.get(reverse("trip-confirmation", args=[own_trip.pk]))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "TRIP CONFIRMATION")
        self.assertContains(page, "ABC1234")
        self.assertContains(page, "Waiting for Campus Pastor approval")
        self.assertContains(page, "Present this confirmation to your Campus Pastor for approval")
        self.assertEqual(self.client.get(reverse("trip-confirmation", args=[other_trip.pk])).status_code, 404)
        history = self.client.get(reverse("booking-history"), HTTP_X_REQUESTED_WITH="XMLHttpRequest").json()
        self.assertEqual(history["data_entries"][0]["confirmation_url"], reverse("trip-confirmation", args=[own_trip.pk]))

    def test_trip_page_has_saved_panel_error_banner_and_usable_button(self):
        self.client.force_login(self.leader)
        page = self.client.get(reverse("cashier_entry")).content.decode()
        for element_id in ("trip-saved-panel", "trip-error-banner", "trip-error-copy"):
            self.assertIn(f'id="{element_id}"', page)
        self.assertIn("novalidate", page)
        self.assertIn("View Trip History", page)
        self.assertIn("Present this confirmation to your Campus Pastor for approval", page)
        self.assertIn(f'href="{reverse("booking-history")}"', page)
        self.assertNotIn('data-trip-form-target="submitBtn" disabled', page)

    def test_incomplete_entry_answers_with_field_errors(self):
        self.client.force_login(self.leader)
        response = self.client.post(reverse("cashier_entry"), {"plate_num": "", "passengers_data": "[]"},
                                    HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 400)
        body = response.json()
        self.assertEqual(body["status"], "error")
        self.assertIn("campus", body["errors"])


class SupportErrorBannerTests(SimpleTestCase):
    """Classic pages show errors in the lasting banner instead of a browser alert()."""

    def test_banner_carries_version_and_copy_button(self):
        banner = render_to_string("partials/support_error_banner.html", {"app_version": "9.9.9", "it_request_form_url": "https://example.org/form"})
        self.assertIn("window.showSupportError", banner)
        self.assertIn("app_version: '9.9.9'", banner)
        self.assertIn("Copy details for IT support", banner)

    def test_every_page_that_reports_errors_includes_the_banner(self):
        template_root = Path(settings.BASE_DIR) / "templates"
        include_tag = "partials/support_error_banner.html"
        for template_path in template_root.rglob("*.html"):
            source = template_path.read_text(encoding="utf-8")
            if "showSupportError(" not in source or template_path.name == "support_error_banner.html":
                continue
            has_banner = include_tag in source or ("extends 'Pastor/base.html'" in source and include_tag in (template_root / "Pastor/base.html").read_text(encoding="utf-8"))
            self.assertTrue(has_banner, f"{template_path.name} calls showSupportError without the banner")
            self.assertNotRegex(source, r"\balert\(", f"{template_path.name} still uses alert()")
