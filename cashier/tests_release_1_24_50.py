"""Release 1.24.50: edits to an existing remark are written to the audit log."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase
from django.utils import timezone

from cashier.models import Cashier
from cashier.release_notes_data import RELEASES
from cashier.tests_release_1_24_24 import AuditCaptureTestCase, entries


class RewordedRemarkTests(AuditCaptureTestCase):
    def setUp(self):
        super().setUp()
        self.trip = Cashier.objects.create(leader=self.leader, campus=self.leader.campus, date=timezone.localdate(), time_arrived=timezone.now())
        self.client.force_login(self.pastor)

    def test_rewording_keeps_the_wording_before_and_after(self):
        from django.urls import reverse
        url = reverse("submit-remark", args=[self.trip.id])
        for remark in ("Checked with the leader", "Checked with the leader and the driver"):
            self.assertEqual(self.client.post(url, data=json.dumps({"remarks": remark}), content_type="application/json").status_code, 200)
        self.assertEqual(len(entries("add_remark")), 1)
        entry = entries("update_remark")[0]
        self.assertEqual((entry.actor, entry.old_value, entry.new_value), (self.pastor, {"remark": "Checked with the leader"}, {"trip": self.trip.id, "remark": "Checked with the leader and the driver"}))

    def test_saving_the_same_wording_adds_nothing(self):
        from django.urls import reverse
        url = reverse("submit-remark", args=[self.trip.id])
        for _ in range(2):
            self.client.post(url, data=json.dumps({"remarks": "Same words"}), content_type="application/json")
        self.assertEqual(entries("update_remark"), [])

    def test_entry_reads_in_plain_words(self):
        from ops_reports.audit_display import ACTION_LABELS
        self.assertEqual(ACTION_LABELS["update_remark"], "Reworded a remark")


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_51.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
