"""Release 1.24.10: the Alerts badge counts unread alerts; a failing reports page shows a message, not a blank screen."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
SOURCE_FOLDER = FRONTEND_FOLDER / "src"


def source_of(relative_path):
    return (SOURCE_FOLDER / relative_path).read_text(encoding="utf-8")


class PageErrorBoundaryTests(SimpleTestCase):
    def test_every_page_is_drawn_inside_the_boundary(self):
        app = source_of("App.tsx")
        self.assertIn("<PageErrorBoundary key={value}><Page /></PageErrorBoundary>", app)
        self.assertEqual(app.count("<Page />"), 1)

    def test_boundary_offers_a_reload_and_keeps_the_menu(self):
        boundary = source_of("components/PageErrorBoundary.tsx")
        for expected in ("getDerivedStateFromError", "This page could not be shown.", "Reload the page", 'role="alert"'):
            self.assertIn(expected, boundary)


class NotificationSettingsAnswerTests(SimpleTestCase):
    def test_both_settings_requests_complete_the_answer(self):
        api = source_of("lib/api.ts")
        self.assertEqual(api.count(".then(completePreferences)"), 2)


class UnreadBadgeTests(SimpleTestCase):
    def test_menu_badge_and_alerts_page_share_one_list_and_one_read_state(self):
        sidebar, alerts_page = source_of("components/Sidebar.tsx"), source_of("pages/Alerts.tsx")
        for page_source in (sidebar, alerts_page):
            self.assertIn("useAlertFeed()", page_source)
            self.assertIn("mergeAlerts(", page_source)
        self.assertIn("unread alerts", sidebar)
        self.assertNotIn("alertCount = buildAlerts(", sidebar)

    def test_alert_feed_is_asked_once_at_a_time(self):
        feed = source_of("lib/useAlertFeed.ts")
        self.assertIn("if (isLoading) return;", feed)
        self.assertIn("useSyncExternalStore", feed)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_11.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = source_of("data/releases.ts")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
