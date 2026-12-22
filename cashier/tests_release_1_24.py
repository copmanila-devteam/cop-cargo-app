"""Release 1.24.0: animated CarGO logo as the opening and loading screen."""
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus

TEMPLATE_ROOT = Path(settings.BASE_DIR) / "templates"
LOADER_INCLUDE = "{% include 'partials/cargo_loader.html' %}"
# Full pages that deliberately have no loader. A new full page must either include it or be listed here.
PAGES_WITHOUT_LOADER = {
    "error_pages/403_page.html", "error_pages/404_page.html", "error_pages/500_page.html", "error_pages/503_page.html",  # shown when the app is down
    "Accountant/index.html",  # not used by any view
    "ops_reports/index.html",  # built from ops_reports/frontend/index.html, which holds its own copy of the loader
    "invite/invite_form.html", "invite/invite_done.html", "invite/invite_expired.html",  # public invite link: no splash for first-time visitors
    "offline.html",  # 1.24.38: shown by the installed app with no connection, so it loads nothing else
}


def full_page_templates():
    for template_path in sorted(TEMPLATE_ROOT.rglob("*.html")):
        relative_path = template_path.relative_to(TEMPLATE_ROOT).as_posix()
        if template_path.name.startswith("old_") or relative_path.startswith("partials/"):
            continue
        source = template_path.read_text(encoding="utf-8")
        if "<body" not in source:
            continue
        yield relative_path, source


class LoaderPartialTests(SimpleTestCase):
    def test_partial_holds_every_part_of_the_logo(self):
        markup = render_to_string("partials/cargo_loader.html")
        self.assertIn('id="cargo-loader"', markup)
        self.assertIn('role="status"', markup)
        self.assertEqual(markup.count('class="logo-title-letter"'), 17)  # CATHEDRAL OF PRAISE
        self.assertEqual(markup.count('class="logo-main-letter"'), 5)  # C A R G O
        for part in ("logo-bar", "logo-pin-drop", "logo-pin-bob", "logo-end-pin-drop", "logo-end-pin-bob", "logo-target", "logo-bar-shine"):
            self.assertIn(part, markup)
        self.assertIn("/static/css/cargo-loader.css", markup)
        self.assertIn("/static/js/cargo-loader.js", markup)

    def test_style_and_script_files_are_served_as_static_files(self):
        for static_path in ("css/cargo-loader.css", "js/cargo-loader.js"):
            self.assertTrue(finders.find(static_path), f"{static_path} is missing from the static folder")

    def test_stylesheet_respects_reduced_motion_and_has_a_failsafe(self):
        stylesheet = (Path(settings.BASE_DIR) / "static/css/cargo-loader.css").read_text(encoding="utf-8")
        self.assertIn("prefers-reduced-motion: reduce", stylesheet)
        self.assertIn("cargo-loader-failsafe", stylesheet)


class LoaderOnEveryPageTests(SimpleTestCase):
    def test_every_full_page_includes_the_loader_right_after_body(self):
        pages_checked = 0
        for relative_path, source in full_page_templates():
            if relative_path in PAGES_WITHOUT_LOADER:
                continue
            if "{% extends" in source and "<body" not in source:
                continue
            self.assertRegex(source, r"<body[^>]*>\s*" + re.escape(LOADER_INCLUDE),
                             f"{relative_path} must include the loader straight after <body>")
            pages_checked += 1
        self.assertGreaterEqual(pages_checked, 13)

    def test_pages_without_a_loader_are_known(self):
        pages_with_body = {relative_path for relative_path, _ in full_page_templates()}
        for relative_path in PAGES_WITHOUT_LOADER - {"ops_reports/index.html"}:
            self.assertIn(relative_path, pages_with_body)

    def test_reports_app_page_starts_with_the_loader_until_react_takes_over(self):
        source = (Path(settings.BASE_DIR) / "ops_reports/frontend/index.html").read_text(encoding="utf-8")
        root_start = source.index('<div id="root">')
        self.assertIn('id="cargo-loader"', source[root_start:])
        self.assertIn("cargo-loader--loading", source[root_start:])
        self.assertIn("/static/css/cargo-loader.css", source[:root_start])


class LoaderInServedPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        cls.leader = get_user_model().objects.create_user(
            email="leader@example.org", password="correct-horse", type="LE", campus=cls.campus,
            first_name="Hope", last_name="Aquino")

    def test_login_page_shows_the_loader(self):
        response = self.client.get(reverse("login-cargo"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="cargo-loader"')

    def test_signed_in_page_shows_the_loader(self):
        self.client.force_login(self.leader)
        response = self.client.get(reverse("release-notes"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="cargo-loader"')


class VersionMilestoneTests(TestCase):
    def test_footer_version_matches_the_newest_release_note(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_1.py).
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.client.force_login(get_user_model().objects.create_user(
            email="reader@example.org", password="correct-horse", type="LE", campus=campus))
        page = self.client.get(reverse("release-notes")).content.decode()
        newest_version = re.search(r'version-badge">v([\d.]+)<', page).group(1)
        self.assertEqual(newest_version, settings.APP_VERSION)
