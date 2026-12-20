"""Release 1.24.11: Leaders share the invite link with Copy, Share and a QR code."""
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
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
STATIC_SCRIPTS = PROJECT_ROOT / "static" / "js"


def make_leader(email):
    campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
    return get_user_model().objects.create_user(email=email, password="correct-horse", type="LE", campus=campus, is_active_leader=True)


class InviteSharingPageTests(TestCase):
    def setUp(self):
        self.client.force_login(make_leader("leader@example.org"))

    def test_members_page_offers_copy_share_and_qr_code(self):
        response = self.client.get(reverse("manage-attendees"))
        self.assertEqual(response.status_code, 200)
        for expected in ("Copy link", "Share link", "Show QR code", "Save picture", "Show full screen",
                         'data-attendees-target="qrCanvas"', 'data-attendees-target="qrFullCanvas"', 'data-attendees-target="qrModal"'):
            self.assertContains(response, expected)

    def test_qr_library_is_loaded_before_the_page_script(self):
        page = self.client.get(reverse("manage-attendees")).content.decode()
        self.assertLess(page.index("js/vendor/qrcode-generator.js"), page.index("js/attendees.js"))

    def test_sharing_buttons_stay_hidden_until_the_link_has_loaded(self):
        page = self.client.get(reverse("manage-attendees")).content.decode()
        self.assertRegex(page, r'class="[^"]*d-none[^"]*" data-attendees-target="inviteActions"')
        self.assertRegex(page, r'class="[^"]*d-none[^"]*" data-attendees-target="qrPanel"')

    def test_invite_link_the_qr_code_carries_is_the_public_invite_page(self):
        answer = self.client.get(reverse("my-invite-link")).json()
        self.assertEqual(answer["Status"], "Success")
        self.assertRegex(answer["url"], r"^http://testserver/.*invite/[0-9a-f-]{36}/$")


class InviteSharingScriptTests(SimpleTestCase):
    def test_static_files_are_found_by_collectstatic(self):
        for static_path in ("js/vendor/qrcode-generator.js", "js/invite-qr.js", "js/attendees.js"):
            self.assertIsNotNone(finders.find(static_path), static_path)

    def test_library_keeps_its_licence_notice(self):
        library = (STATIC_SCRIPTS / "vendor" / "qrcode-generator.js").read_text(encoding="utf-8")
        self.assertIn("Copyright (c) 2009 Kazuhiko Arase", library)
        self.assertIn("MIT license", library)

    def test_qr_code_is_redrawn_when_the_link_loads_or_changes(self):
        page_script = (STATIC_SCRIPTS / "attendees.js").read_text(encoding="utf-8")
        self.assertEqual(page_script.count("this._refreshInviteSharing();"), 2)
        for expected in ("toggleInviteQr(){", "shareInviteLink(){", "saveInviteQr(){", "showInviteQrFullScreen(){", "cargo-invite-qr.png"):
            self.assertIn(expected, page_script)

    def test_qr_code_has_a_quiet_zone(self):
        # Logo and error correction level are checked in tests_release_1_24_12.py.
        qr_script = (STATIC_SCRIPTS / "invite-qr.js").read_text(encoding="utf-8")
        self.assertIn("const QUIET_ZONE_MODULES = 4;", qr_script)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_12.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = (FRONTEND_FOLDER / "src" / "data" / "releases.ts").read_text(encoding="utf-8")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
