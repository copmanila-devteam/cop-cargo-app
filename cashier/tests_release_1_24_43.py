"""Release 1.24.43: leader account decision reason in Remarks, by the role of who decided."""
import json
import re
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

from cashier.release_notes_data import RELEASES
from cashier.remarks_views import latest_account_decisions
from cashier.tests_release_1_24_24 import AuditCaptureTestCase, make_user

PROJECT_ROOT = Path(settings.BASE_DIR)


class AccountDecisionRemarksTests(AuditCaptureTestCase):
    def setUp(self):
        super().setUp()
        self.pastor.first_name, self.pastor.last_name = "Paolo", "Santos"
        self.pastor.save()
        self.new_leader = make_user("new-leader@example.org", "LE")
        self.client.force_login(self.pastor)

    def test_rejection_reason_is_filed_under_the_role_of_who_decided(self):
        from django.urls import reverse
        response = self.client.post(reverse("reject-leader", args=[self.new_leader.id]), data=json.dumps({"remarks": "Not in my Go Group"}), content_type="application/json")
        self.assertEqual(response.status_code, 200)
        decision = latest_account_decisions([self.new_leader.id])[self.new_leader.id]
        self.assertEqual((decision["decision"], decision["remarks"], decision["role"], decision["decided_by"]), ("Rejected", "Not in my Go Group", self.pastor.get_type_display(), "Paolo Santos"))
        self.assertRegex(decision["decided_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")

    def test_the_latest_decision_wins_and_an_administrator_is_named_system_admin(self):
        from django.urls import reverse
        self.client.post(reverse("reject-leader", args=[self.new_leader.id]), data=json.dumps({"remarks": "Wrong campus"}), content_type="application/json")
        self.pastor.is_superuser = True
        self.pastor.save()
        self.new_leader.is_active = True
        self.new_leader.save()
        self.client.post(reverse("approve_leader", args=[self.new_leader.id]), data=json.dumps({"remarks": "Campus fixed"}), content_type="application/json")
        decision = latest_account_decisions([self.new_leader.id])[self.new_leader.id]
        self.assertEqual((decision["decision"], decision["remarks"], decision["role"]), ("Approved", "Campus fixed", "System Admin"))

    def test_pending_list_carries_the_earlier_decision(self):
        from django.urls import reverse
        self.client.post(reverse("reject-leader", args=[self.new_leader.id]), data=json.dumps({"remarks": "Ask again next month"}), content_type="application/json")
        self.new_leader.is_active = True
        self.new_leader.save()
        leaders = {leader["email"]: leader for leader in self.client.get(reverse("accounts_api_list")).json()["leaders"]}
        self.assertEqual(leaders["new-leader@example.org"]["decision"]["remarks"], "Ask again next month")

    def test_accounts_never_decided_have_no_decision(self):
        self.assertEqual(latest_account_decisions([self.new_leader.id]), {})

    def test_pages_show_the_remark_under_the_role(self):
        page = (PROJECT_ROOT / "templates" / "Pastor" / "account_approvals.html").read_text(encoding="utf-8")
        self.assertIn("<th>Remarks</th>", page)
        self.assertIn("decisionRemarkHtml(leader.decision)", page)
        people = (PROJECT_ROOT / "ops_reports" / "frontend" / "src" / "lib" / "people.ts").read_text(encoding="utf-8")
        self.assertIn("`${decision.role || 'Decision'} Remarks`", people)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        frontend = Path(settings.BASE_DIR) / "ops_reports" / "frontend"
        # The exact version is checked by the newest release test file (tests_release_1_24_44.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        self.assertEqual(re.search(r"version: '([\d.]+)'", (frontend / "src" / "data" / "releases.ts").read_text(encoding="utf-8")).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (frontend / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((frontend / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
