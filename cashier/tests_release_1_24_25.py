"""Release 1.24.25: loading bar on the Live board while new trips are checked and downloaded."""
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


class LiveBoardLoadingBarTests(SimpleTestCase):
    def test_both_requests_for_new_trips_drive_the_bar(self):
        self.assertIn("await trackLiveRequest(fetchLiveUpdates());", source_of("lib/useLiveUpdates.ts"))
        self.assertIn("await trackLiveRequest(fetchRecords(range));", source_of("main.tsx"))

    def test_live_board_shows_the_bar_with_words_for_screen_readers(self):
        board = source_of("pages/LiveBoard.tsx")
        for expected in ("useLiveActivity()", "role=\"status\" aria-live=\"polite\"", "Checking for new trips…", "Up to date. Last checked"):
            self.assertIn(expected, board)

    def test_bar_stops_moving_for_reduced_motion(self):
        styles = source_of("styles.css")
        self.assertIn(".live-bar.on .live-bar-track i{opacity:1;animation:live-bar-slide", styles)
        self.assertIn("@media (prefers-reduced-motion:reduce){.live-bar.on .live-bar-track i{animation:none", styles)

    def test_tracking_hands_the_request_back_unchanged(self):
        store = source_of("lib/liveActivity.ts")
        self.assertIn("return request;", store)
        self.assertIn("export const SHORTEST_BAR_MS = 700;", store)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_26.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = source_of("data/releases.ts")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
