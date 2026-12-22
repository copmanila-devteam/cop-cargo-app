"""Release 1.24.41: CarGO opens without a connection; one-press install."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)


class OfflineAppTests(TestCase):
    def setUp(self):
        self.worker = self.client.get("/service-worker.js").content.decode()

    def test_pages_come_from_the_server_first_and_a_kept_copy_is_the_fallback(self):
        page_handler = self.worker[self.worker.index("async function pageFromServerFirst"):self.worker.index("async function staticFileKeptFirst")]
        self.assertLess(page_handler.index("await fetch(request)"), page_handler.index("caches.match(request, {cacheName: PAGE_CACHE})"))
        self.assertIn("request.method === 'GET' && response.ok && response.type === 'basic' && !pathIsUnder(url, PATHS_NEVER_KEPT)", page_handler)
        self.assertIn("const PATHS_NEVER_KEPT = ['/reset', '/password', '/invite', '/admin'];", self.worker)
        self.assertIn("caches.match(OFFLINE_URL", page_handler)

    def test_signing_out_or_the_sign_in_page_erases_kept_pages(self):
        self.assertIn("const PATHS_THAT_END_A_SESSION = ['/login', '/logout'];", self.worker)
        self.assertIn("await caches.delete(PAGE_CACHE);", self.worker)
        self.assertTrue(reverse("login-cargo").startswith("/login"))
        self.assertTrue(reverse("logout-cargo").startswith("/logout"))

    def test_only_site_files_and_pages_are_kept_never_data(self):
        fetch_handler = self.worker[self.worker.index("self.addEventListener('fetch'"):]
        self.assertIn("url.pathname.startsWith('/static/')", fetch_handler)
        self.assertIn("LIBRARY_HOSTS.includes(url.hostname)", fetch_handler)
        # 1.24.62 adds a third handler for /user-guide/ files only (server first, then the saved guide).
        self.assertEqual(fetch_handler.count("event.respondWith("), 3)
        self.assertIn("pathIsUnder(url, ['/user-guide'])", fetch_handler)

    def test_old_caches_are_removed_when_the_worker_updates(self):
        self.assertIn("names.filter(name => !currentCaches.includes(name)).map(name => caches.delete(name))", self.worker)

    def test_every_page_warns_when_there_is_no_connection(self):
        page = self.client.get(reverse("login-cargo")).content.decode()
        self.assertIn("No internet connection. This page may be out of date, and changes cannot be saved.", page)
        self.assertIn("window.addEventListener('offline', showOrHideOfflineNotice);", page)

    def test_install_window_is_kept_for_the_button(self):
        page = self.client.get(reverse("login-cargo")).content.decode()
        self.assertIn("window.cargoInstallPrompt = event;", page)
        self.assertIn("var browserInstallPrompt = window.cargoInstallPrompt;", page)
        self.assertEqual(page.count("addEventListener('beforeinstallprompt'"), 1)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_42.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
