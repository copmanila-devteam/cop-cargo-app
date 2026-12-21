"""Release 1.24.36: Leader page icons drawn whole, and one icon per menu item."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase

from cashier.models import Campus
from cashier.release_notes_data import RELEASES


class LeaderIconTests(TestCase):
    def setUp(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.client.force_login(get_user_model().objects.create_user(email="leader@example.org", password="correct-horse-battery", type="LE", campus=campus, is_active_leader=True))
        self.page = self.client.get("/trip", follow=True).content.decode()

    def test_every_drawing_on_the_trip_page_has_a_view_box(self):
        for svg_tag in re.findall(r"<svg[^>]*>", self.page):
            self.assertIn("viewBox=", svg_tag, svg_tag)

    def test_menu_items_have_different_pictures(self):
        drawings = []
        for label in ("Trip", "CarGO Members", "Vouchers", "Trip History"):
            label_at = self.page.index(f'<span class="leader-nav-label">{label}</span>')
            svg_start = self.page.rindex("<svg", 0, label_at)
            drawings.append(self.page[self.page.index(">", svg_start) + 1:self.page.index("</svg>", svg_start)])
        self.assertEqual(len(set(drawings)), 4)



class SignUpCampusFieldTests(SimpleTestCase):
    def test_campus_field_is_full_width_with_a_plain_label_and_glows(self):
        page = (Path(settings.BASE_DIR) / "templates" / "Registration" / "register.html").read_text(encoding="utf-8")
        self.assertIn("{{form.campus.label}}", page)
        self.assertNotIn("label_tag", page)
        self.assertIn(".input-group .cargo-combobox { flex: 1 1 100%; width: 100%; }", page)
        self.assertIn(".input-group .cargo-combobox:has(select[required]:invalid) .cargo-combobox-input {", page)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_37.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
