"""Release 1.24.28: browser and system versions on the Sign-ins page, plus graphs."""
import re
from collections import Counter
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from cashier.models import Campus
from cashier.release_notes_data import RELEASES
from ops_reports.models import LoginAttempt
from ops_reports.sign_in_analytics import BREAKDOWN_ROWS_SHOWN, RECENT_DAYS, breakdown_rows, describe_browser, sign_in_graph

PROJECT_ROOT = Path(settings.BASE_DIR)
FRONTEND_FOLDER = PROJECT_ROOT / "ops_reports" / "frontend"
SOURCE_FOLDER = FRONTEND_FOLDER / "src"
PASSWORD = "correct-horse-battery"
SIGN_INS_URL = "/reports/api/sign-ins/"
ANDROID_CHROME = "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"
IPHONE_SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
IPHONE_CHROME = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/130.0.6723.90 Mobile/15E148 Safari/604.1"
WINDOWS_EDGE = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
WINDOWS_7_FIREFOX = "Mozilla/5.0 (Windows NT 6.1; Win64; x64; rv:115.0) Gecko/20100101 Firefox/115.0"
MAC_SAFARI = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15"
SAMSUNG_INTERNET = "Mozilla/5.0 (Linux; Android 13; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/25.0 Chrome/121.0.0.0 Mobile Safari/537.36"
LINUX_FIREFOX = "Mozilla/5.0 (X11; Linux x86_64; rv:128.0) Gecko/20100101 Firefox/128.0"


def source_of(relative_path):
    return (SOURCE_FOLDER / relative_path).read_text(encoding="utf-8")


def sign_in_try(days_ago=0, succeeded=True, browser=ANDROID_CHROME, email="leader@example.org"):
    one_try = LoginAttempt.objects.create(email=email, success=succeeded, browser=browser)
    LoginAttempt.objects.filter(pk=one_try.pk).update(at=timezone.now() - timedelta(days=days_ago))
    return one_try


class BrowserAndSystemVersionTests(SimpleTestCase):
    def test_versions_are_read_from_the_browser_description(self):
        expected = {
            ANDROID_CHROME: ("Chrome 131", "Android 14"), IPHONE_SAFARI: ("Safari 18.1", "iPhone 18.1"), IPHONE_CHROME: ("Chrome 130", "iPhone 17.6"),
            WINDOWS_EDGE: ("Edge 131", "Windows 10 or 11"), WINDOWS_7_FIREFOX: ("Firefox 115", "Windows 7"), MAC_SAFARI: ("Safari 17.4", "Mac 10.15"),
            SAMSUNG_INTERNET: ("Samsung Internet 25", "Android 13"), LINUX_FIREFOX: ("Firefox 128", "Linux"),
        }
        for user_agent, (browser_detail, system_detail) in expected.items():
            described = describe_browser(user_agent)
            self.assertEqual((described["browser_detail"], described["system_detail"]), (browser_detail, system_detail), user_agent)

    def test_the_older_label_is_unchanged(self):
        self.assertEqual(describe_browser(ANDROID_CHROME)["label"], "Chrome on Android")

    def test_unknown_or_missing_descriptions_do_not_break(self):
        self.assertEqual(describe_browser("")["browser_detail"], "")
        strange = describe_browser("curl/8.4.0")
        self.assertEqual((strange["browser_detail"], strange["system_detail"], strange["browser_version"]), ("Other browser", "Other system", ""))

    def test_small_groups_are_added_up_as_other(self):
        rows = breakdown_rows(Counter({f"Browser {number}": number for number in range(1, BREAKDOWN_ROWS_SHOWN + 3)}))
        self.assertEqual(len(rows), BREAKDOWN_ROWS_SHOWN + 1)
        self.assertEqual(rows[0], {"name": f"Browser {BREAKDOWN_ROWS_SHOWN + 2}", "count": BREAKDOWN_ROWS_SHOWN + 2})
        self.assertEqual(rows[-1], {"name": "Other", "count": 1 + 2})


class SignInGraphTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_graph_counts_each_day_and_each_browser(self):
        sign_in_try(0), sign_in_try(0, browser=WINDOWS_EDGE), sign_in_try(0, succeeded=False, browser=IPHONE_SAFARI)
        sign_in_try(3), sign_in_try(RECENT_DAYS + 5)
        graph = sign_in_graph()
        self.assertEqual(len(graph["daily"]), RECENT_DAYS)
        self.assertEqual((graph["daily"][-1]["signed_in"], graph["daily"][-1]["failed"]), (2, 1))
        self.assertEqual(graph["daily"][-4]["signed_in"], 1)
        self.assertEqual(sum(day["signed_in"] for day in graph["daily"]), 3)
        self.assertEqual(graph["browsers"], [{"name": "Chrome 131", "count": 2}, {"name": "Edge 131", "count": 1}])
        self.assertEqual(graph["systems"], [{"name": "Android 14", "count": 2}, {"name": "Windows 10 or 11", "count": 1}])
        self.assertEqual(graph["devices"], [{"name": "Phone", "count": 2}, {"name": "Computer", "count": 1}])

    def test_graph_is_empty_but_whole_with_no_sign_ins(self):
        graph = sign_in_graph()
        self.assertEqual((len(graph["daily"]), graph["browsers"], graph["systems"], graph["devices"]), (RECENT_DAYS, [], [], []))

    def test_api_sends_the_graph_and_the_versions(self):
        campus, _ = Campus.objects.get_or_create(id=1, defaults={"name": "Campus Main"})
        system_admin = get_user_model().objects.create_user(email="sysadmin@example.org", password=PASSWORD, type="ADMIN", campus=campus, is_superuser=True)
        leader = get_user_model().objects.create_user(email="leader@example.org", password=PASSWORD, type="LE", campus=campus)
        LoginAttempt.objects.create(email=leader.email, user=leader, success=True, browser=ANDROID_CHROME)
        self.client.force_login(system_admin)
        answer = self.client.get(SIGN_INS_URL).json()
        person = next(row for row in answer["people"] if row["email"] == leader.email)
        self.assertEqual((person["browser_detail"], person["system_detail"], person["browser"]), ("Chrome 131", "Android 14", "Chrome on Android"))
        leader_try = next(one_try for one_try in answer["latest"] if one_try["email"] == leader.email)
        self.assertEqual((leader_try["browser_detail"], leader_try["system_detail"]), ("Chrome 131", "Android 14"))
        self.assertEqual(set(answer["graph"]), {"daily", "browsers", "systems", "devices"})


class ReportsAppTests(SimpleTestCase):
    def test_sign_ins_page_shows_the_graphs_and_the_new_columns(self):
        page = source_of("pages/SignIns.tsx")
        for expected in ("<SignInCharts graph={analytics.graph}", '<Th k="system_detail">System</Th>', "person.browser_detail || 'Not recorded'"):
            self.assertIn(expected, page)

    def test_failed_tries_are_not_told_apart_by_colour_alone(self):
        charts = source_of("components/SignInCharts.tsx")
        for expected in ('id="failed-hatch"', 'role="img"', "Show the numbers", "<title>"):
            self.assertIn(expected, charts)


class VersionMilestoneTests(SimpleTestCase):
    def test_version_is_the_same_in_every_place(self):
        # The exact version is checked by the newest release test file (tests_release_1_24_29.py).
        self.assertEqual(RELEASES[0]["version"], settings.APP_VERSION)
        reports_release_notes = source_of("data/releases.ts")
        self.assertEqual(re.search(r"version: '([\d.]+)'", reports_release_notes).group(1), settings.APP_VERSION)
        self.assertIn(f'"version": "{settings.APP_VERSION}"', (FRONTEND_FOLDER / "package.json").read_text(encoding="utf-8"))
        self.assertEqual((FRONTEND_FOLDER / "package-lock.json").read_text(encoding="utf-8")[:400].count(f'"version": "{settings.APP_VERSION}"'), 2)
