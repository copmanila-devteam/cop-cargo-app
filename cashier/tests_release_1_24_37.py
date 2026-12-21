"""Release 1.24.37: hide dropdown choices from Manage data."""
import re
from datetime import date, time
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase

from Account.forms import RegistrationForm
from cashier.forms import CashierEntryForm
from cashier.models import Campus, City, Event, ServiceSchedule, SubsidyType, Vehicle
from cashier.release_notes_data import RELEASES
from cashier.utils import event_for_campus, schedules_for_campus
from ops_reports.manage_views import TABLES, display_value


class HiddenChoicesTests(TestCase):
    def setUp(self):
        self.main, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.old_campus = Campus.objects.create(name="Campus Closed", is_hidden=True)

    def test_hidden_choices_leave_the_trip_dropdowns(self):
        City.objects.create(name="Shown City"); City.objects.create(name="Hidden City", is_hidden=True)
        Vehicle.objects.create(name="Jeep", peso_price=100); Vehicle.objects.create(name="Old Bus", peso_price=100, is_hidden=True)
        SubsidyType.objects.create(name="Rental"); SubsidyType.objects.create(name="Old Type", is_hidden=True)
        form = CashierEntryForm()
        for field_name, hidden_name in (("campus", "Campus Closed"), ("start_location", "Hidden City"), ("vehicle", "Old Bus"), ("subsidy_type", "Old Type")):
            names = [str(choice) for choice in form.fields[field_name].queryset]
            self.assertNotIn(hidden_name, names, field_name)
            self.assertTrue(names, field_name)

    def test_hidden_campus_leaves_create_an_account(self):
        names = [campus.name for campus in RegistrationForm().fields["campus"].queryset]
        self.assertIn("Campus Main", names)
        self.assertNotIn("Campus Closed", names)

    def test_hidden_schedule_and_event_are_left_out(self):
        shown = ServiceSchedule.objects.create(campus=self.main, days="THU", time=time(15, 0))
        ServiceSchedule.objects.create(campus=self.main, days="THU", time=time(18, 0), is_hidden=True)
        self.assertEqual(list(schedules_for_campus(self.main.pk)), [shown])
        Event.objects.create(name="Hidden Night", start_date=date(2026, 12, 24), is_hidden=True)
        self.assertIsNone(event_for_campus(self.main.pk, date(2026, 12, 24)))
        shown_event = Event.objects.create(name="Candlelight", start_date=date(2026, 12, 24))
        self.assertEqual(event_for_campus(self.main.pk, date(2026, 12, 24)), shown_event)

    def test_manage_data_offers_the_tick_box_and_shows_the_state(self):
        for table_key in ("campuses", "cities", "vehicles", "services", "events", "subsidies"):
            self.assertIn("is_hidden", TABLES[table_key].fields, table_key)
        self.assertEqual(display_value(self.old_campus, "is_hidden"), "Hidden")
        self.assertEqual(display_value(self.main, "is_hidden"), "Shown")

    def test_old_records_still_point_at_hidden_choices(self):
        self.assertTrue(Campus.objects.filter(name="Campus Closed").exists())


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_38.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
