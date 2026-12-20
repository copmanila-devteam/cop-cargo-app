"""Release 1.24.3: readable link buttons, one look for form controls, and searchable dropdowns with more than 10 choices."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
COMBOBOX_SCRIPT = "js/cargo-combobox.js"


def static_source(relative_path):
    return (PROJECT_ROOT / "static" / relative_path).read_text(encoding="utf-8")


class ReadableLinkButtonTests(SimpleTestCase):
    def test_link_colour_rule_no_longer_outweighs_button_classes(self):
        theme = static_source("css/cargo-theme.css")
        self.assertIn(":where(a:not(.btn)) { color: var(--cargo-accent); }", theme)
        # The old rule, at the start of a line, painted green text on the green "View reports" button.
        self.assertIsNone(re.search(r"^a:not\(\.btn\) \{", theme, flags=re.MULTILINE))

    def test_light_filled_buttons_keep_dark_text(self):
        self.assertIn(".btn-warning, .btn-light { color: var(--cargo-ink) !important; }", static_source("css/cargo-theme.css"))


class FormControlStyleTests(SimpleTestCase):
    def test_text_boxes_dropdowns_and_text_areas_share_one_rule(self):
        theme = static_source("css/cargo-theme.css")
        self.assertIn(".form-control, .form-select, select:not([class]), textarea:not([class]), select.form-control {", theme)
        self.assertIn(".form-control:focus, .form-select:focus, select:not([class]):focus, textarea:not([class]):focus {", theme)


class SearchableDropdownTests(TestCase):
    def test_script_is_served_and_loaded_with_every_page(self):
        self.assertIsNotNone(finders.find(COMBOBOX_SCRIPT))
        self.assertIn(COMBOBOX_SCRIPT, render_to_string("partials/cargo_loader.html"))

    def test_only_dropdowns_with_more_than_ten_choices_are_changed(self):
        script = static_source(COMBOBOX_SCRIPT)
        self.assertIn("var MINIMUM_CHOICES_FOR_SEARCH = 11;", script)
        self.assertIn("data-no-combobox", script)

    def test_the_real_dropdown_stays_in_the_form(self):
        script = static_source(COMBOBOX_SCRIPT)
        self.assertIn("wrapper.appendChild(select);", script)
        self.assertIn("new Event('change', { bubbles: true })", script)

    def test_trip_page_loads_the_script(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.client.force_login(get_user_model().objects.create_user(
            email="leader@example.org", password="correct-horse", type="LE", campus=campus, is_active_leader=True))
        self.assertContains(self.client.get(reverse("cashier_entry")), COMBOBOX_SCRIPT)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_4.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        frontend_folder = PROJECT_ROOT / "ops_reports" / "frontend"
        reports_release_notes = (frontend_folder / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend_folder / "package.json").read_text(encoding="utf-8"))
