"""Release 1.24.105: Server database records."""
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES
from django.db.migrations.loader import MigrationLoader


def source(*parts):
    return Path(settings.BASE_DIR, *parts).read_text(encoding="utf-8")

class ServerMigrationTests(SimpleTestCase):
    def test_the_migrations_applied_on_the_server_are_in_the_release(self):
        loader = MigrationLoader(None)
        for name in ("0006_alter_cashier_capacity", "0007_merge_20261217_1812"):
            self.assertIn(("cashier", name), loader.disk_migrations)

    def test_each_app_has_one_newest_migration(self):
        self.assertEqual(MigrationLoader(None).detect_conflicts(), {})


class VersionTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR, "ops_reports", "frontend")
        self.assertEqual(settings.APP_VERSION, "1.24.105")
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)



class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        self.assertEqual(settings.APP_VERSION, "1.24.105")
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
