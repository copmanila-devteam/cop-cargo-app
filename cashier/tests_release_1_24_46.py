"""Release 1.24.46: screenshot folder as a plain path setting; backups include the screenshots."""
import re
import tempfile
import zipfile
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings, TestCase

from cashier.release_notes_data import RELEASES
from ops_reports import backup_tools, scheduler

PROJECT_ROOT = Path(settings.BASE_DIR)


class ScreenshotFolderSettingTests(SimpleTestCase):
    def test_setting_is_a_plain_string_path_that_the_env_file_can_move(self):
        self.assertIsInstance(settings.ISSUE_SCREENSHOT_ROOT, str)
        settings_source = (PROJECT_ROOT / "cargo_reports" / "settings.py").read_text(encoding="utf-8")
        self.assertIn("ISSUE_SCREENSHOT_ROOT = os.environ.get('ISSUE_SCREENSHOT_ROOT') or str(BASE_DIR / 'private' / 'issue_screenshots')", settings_source)
        self.assertIn("ISSUE_SCREENSHOT_ROOT=", (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8"))

    def test_storage_follows_a_string_path(self):
        from ops_reports.storage import IssueScreenshotStorage
        with tempfile.TemporaryDirectory() as folder, override_settings(ISSUE_SCREENSHOT_ROOT=str(folder)):
            self.assertEqual(Path(IssueScreenshotStorage().location), Path(folder).resolve())


class ScreenshotsInBackupsTests(TestCase):  # 1.24.72: the backup count can be changed on the Settings page
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.backup_folder = Path(temporary.name) / "backups"
        self.screenshot_folder = Path(temporary.name) / "pictures"
        self.backup_folder.mkdir()
        self.screenshot_folder.mkdir()
        settings_override = override_settings(ISSUE_SCREENSHOT_ROOT=str(self.screenshot_folder))
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        for module in (backup_tools, scheduler):
            folder_patch = mock.patch.object(module, "BACKUP_FOLDER", self.backup_folder)
            folder_patch.start()
            self.addCleanup(folder_patch.stop)
        self.database_backup = self.backup_folder / "db.manual.20261221-101500.sqlite3"
        self.database_backup.write_bytes(b"database")

    def test_pictures_are_zipped_beside_the_database_backup(self):
        (self.screenshot_folder / "issue-1.jpg").write_bytes(b"first picture")
        (self.screenshot_folder / "issue-2.png").write_bytes(b"second picture")
        archive_path = backup_tools.archive_issue_screenshots(self.database_backup)
        self.assertEqual(archive_path.name, "screenshots.manual.20261221-101500.zip")
        with zipfile.ZipFile(archive_path) as archive:
            self.assertEqual(sorted(archive.namelist()), ["issue-1.jpg", "issue-2.png"])

    def test_no_zip_when_there_are_no_pictures(self):
        self.assertIsNone(backup_tools.archive_issue_screenshots(self.database_backup))
        self.assertEqual([path.name for path in self.backup_folder.iterdir()], [self.database_backup.name])

    def test_restore_puts_pictures_back_and_keeps_newer_ones(self):
        (self.screenshot_folder / "issue-1.jpg").write_bytes(b"first picture")
        backup_tools.archive_issue_screenshots(self.database_backup)
        (self.screenshot_folder / "issue-1.jpg").unlink()
        (self.screenshot_folder / "issue-9.jpg").write_bytes(b"newer picture")
        self.assertEqual(backup_tools.restore_issue_screenshots(self.database_backup), 1)
        self.assertEqual((self.screenshot_folder / "issue-1.jpg").read_bytes(), b"first picture")
        self.assertTrue((self.screenshot_folder / "issue-9.jpg").is_file())

    def test_restore_never_writes_outside_the_folder(self):
        with zipfile.ZipFile(backup_tools.screenshot_archive_for(self.database_backup), "w") as archive:
            archive.writestr("../escaped.jpg", b"bad")
            archive.writestr("issue-3.jpg", b"good")
        self.assertEqual(backup_tools.restore_issue_screenshots(self.database_backup), 1)
        self.assertFalse((self.screenshot_folder.parent / "escaped.jpg").exists())

    @override_settings(BACKUP_KEEP_HOURLY=1)
    def test_old_hourly_backups_take_their_pictures_file_with_them(self):
        import os
        old_backup = self.backup_folder / "db.hourly.20261220-080000.sqlite3"
        new_backup = self.backup_folder / "db.hourly.20261221-080000.sqlite3"
        for age, path in ((200, old_backup), (100, new_backup)):
            path.write_bytes(b"database")
            backup_tools.screenshot_archive_for(path).write_bytes(b"zip")
            os.utime(path, (path.stat().st_atime, path.stat().st_mtime - age))
        scheduler.prune_automatic_backups()
        self.assertEqual(sorted(path.name for path in self.backup_folder.glob("*hourly*")), ["db.hourly.20261221-080000.sqlite3", "screenshots.hourly.20261221-080000.zip"])

    def test_backup_and_restore_call_the_screenshot_steps(self):
        source = (PROJECT_ROOT / "ops_reports" / "backup_tools.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("        archive_issue_screenshots(destination)"), 2)
        self.assertIn("    restore_issue_screenshots(backup_path)\n    return safety_backup", source.replace("\r\n", "\n"))


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_47.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
