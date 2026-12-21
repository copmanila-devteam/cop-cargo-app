"""Release 1.24.38: installable app (PWA) with a download button on the sign-in page."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.models import Campus
from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)


class InstallableAppTests(TestCase):
    def test_manifest_describes_the_app_with_existing_icons(self):
        response = self.client.get("/manifest.webmanifest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        manifest = json.loads(response.content)
        self.assertEqual((manifest["start_url"], manifest["scope"], manifest["display"], manifest["short_name"]), ("/", "/", "standalone", "CarGO"))
        self.assertEqual({icon["sizes"] for icon in manifest["icons"]}, {"192x192", "512x512"})
        self.assertIn("maskable", {icon["purpose"] for icon in manifest["icons"]})
        for icon in manifest["icons"]:
            self.assertTrue(finders.find(icon["src"].removeprefix(settings.STATIC_URL)), icon["src"])

    def test_service_worker_is_served_from_the_root_and_never_caches_pages(self):
        response = self.client.get("/service-worker.js")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/javascript")
        self.assertEqual(response["Service-Worker-Allowed"], "/")
        script = response.content.decode()
        self.assertIn("if (event.request.mode !== 'navigate') return;", script)
        self.assertIn("fetch(event.request).catch(() => caches.match(OFFLINE_URL))", script)
        self.assertNotIn("cache.put", script)

    def test_offline_page_opens_without_signing_in(self):
        response = self.client.get("/offline/")
        self.assertContains(response, "No internet connection")

    def test_sign_in_page_has_the_download_button_outside_the_form(self):
        page = self.client.get(reverse("login-cargo")).content.decode()
        self.assertIn('<link rel="manifest" href="/manifest.webmanifest">', page)
        self.assertGreater(page.index('id="install-app-button"'), page.index("</form>"))
        self.assertIn("Download the CarGO app", page)
        self.assertIn("Add to Home Screen", page)
        self.assertIn("beforeinstallprompt", page)

    def test_signed_in_pages_carry_the_manifest(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        self.client.force_login(get_user_model().objects.create_user(email="leader@example.org", password="correct-horse-battery", type="LE", campus=campus, is_active_leader=True))
        self.assertIn('rel="manifest"', self.client.get("/trip", follow=True).content.decode())
        for template_name in ("Pastor/base.html", "cashier_list.html", "Accountant/index.html", "Registration/register.html"):
            self.assertIn("partials/pwa_head.html", (PROJECT_ROOT / "templates" / template_name).read_text(encoding="utf-8"), template_name)
        self.assertIn('<link rel="manifest" href="/manifest.webmanifest">', (PROJECT_ROOT / "ops_reports" / "frontend" / "index.html").read_text(encoding="utf-8"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_39.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
