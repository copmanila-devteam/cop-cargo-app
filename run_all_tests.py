"""Run every automated test with one command and write a log and a report.

    python run_all_tests.py

Output goes to test-reports/<date-time>/: report.md (PASS/FAIL summary) and one log per step.
"""
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

PROJECT_FOLDER = Path(__file__).resolve().parent
FRONTEND_FOLDER = PROJECT_FOLDER / "ops_reports" / "frontend"
# cashier/test.py is left out: it needs cargo_list.xlsx, which is not in the repository
DJANGO_TEST_LABELS = ["Account", "ops_reports", "cashier.tests_release_1_23", "cashier.tests_release_1_24", "cashier.tests_release_1_24_1", "cashier.tests_release_1_24_2", "cashier.tests_release_1_24_3", "cashier.tests_release_1_24_4", "cashier.tests_release_1_24_5", "cashier.tests_release_1_24_6", "cashier.tests_release_1_24_7", "cashier.tests_release_1_24_8", "cashier.tests_release_1_24_9", "cashier.tests_release_1_24_10", "cashier.tests_release_1_24_11", "cashier.tests_release_1_24_12", "cashier.tests_release_1_24_13", "cashier.tests_release_1_24_14", "cashier.tests_release_1_24_15", "cashier.tests_release_1_24_16", "cashier.tests_release_1_24_17", "cashier.tests_release_1_24_18", "cashier.tests_release_1_24_19", "cashier.tests_release_1_24_20", "cashier.tests_release_1_24_21", "cashier.tests_release_1_24_22", "cashier.tests_release_1_24_23", "cashier.tests_release_1_24_24", "cashier.tests_release_1_24_25", "cashier.tests_release_1_24_26", "cashier.tests_release_1_24_27", "cashier.tests_release_1_24_28", "cashier.tests_release_1_24_29", "cashier.tests_release_1_24_30", "cashier.tests_release_1_24_32", "cashier.tests_release_1_24_33", "cashier.tests_release_1_24_34", "cashier.tests_release_1_24_35", "cashier.tests_release_1_24_36", "cashier.tests_release_1_24_37", "cashier.tests_release_1_24_38", "cashier.tests_release_1_24_39", "cashier.tests_release_1_24_40", "cashier.tests_release_1_24_41", "cashier.tests_release_1_24_42", "cashier.tests_release_1_24_43", "cashier.tests_release_1_24_44", "cashier.tests_release_1_24_45", "cashier.tests_release_1_24_46", "cashier.tests_release_1_24_47", "cashier.tests_release_1_24_48", "cashier.tests_release_1_24_49", "cashier.tests_release_1_24_50", "cashier.tests_release_1_24_51", "cashier.tests_release_1_24_52", "cashier.tests_release_1_24_53", "cashier.tests_release_1_24_54", "cashier.tests_release_1_24_55", "cashier.tests_release_1_24_56", "cashier.tests_release_1_24_57", "cashier.tests_release_1_24_58", "cashier.tests_release_1_24_59", "cashier.tests_release_1_24_60", "cashier.tests_release_1_24_61", "cashier.tests_release_1_24_62", "cashier.tests_release_1_24_63", "cashier.tests_invite_sign_up", "cashier.tests_release_1_24_64", "cashier.tests_release_1_24_65", "cashier.tests_release_1_24_66", "cashier.tests_release_1_24_67", "cashier.tests_release_1_24_68", "cashier.tests_release_1_24_69", "cashier.tests_release_1_24_70", "cashier.tests_release_1_24_71", "cashier.tests_release_1_24_72", "cashier.tests_release_1_24_73", "cashier.tests_release_1_24_74", "cashier.tests_release_1_24_75", "cashier.tests_release_1_24_76", "cashier.tests_release_1_24_77", "cashier.tests_release_1_24_78", "cashier.tests_release_1_24_79", "cashier.tests_release_1_24_80", "cashier.tests_release_1_24_81", "cashier.tests_release_1_24_82", "cashier.tests_release_1_24_83", "cashier.tests_release_1_24_84", "cashier.tests_release_1_24_85", "cashier.tests_release_1_24_86", "cashier.tests_release_1_24_87", "cashier.tests_release_1_24_88", "cashier.tests_release_1_24_89", "cashier.tests_release_1_24_90", "cashier.tests_release_1_24_91", "cashier.tests_release_1_24_92", "cashier.tests_release_1_24_93", "cashier.tests_release_1_24_94", "cashier.tests_release_1_24_95", "cashier.tests_release_1_24_96", "cashier.tests_release_1_24_97", "cashier.tests_release_1_24_98", "cashier.tests_release_1_24_99", "cashier.tests_release_1_24_100", "cashier.tests_release_1_24_101", "cashier.tests_release_1_24_102", "cashier.tests_release_1_24_103", "cashier.tests_release_1_24_104", "cashier.tests_release_1_24_105", "cashier.tests_release_1_24_105", "e2e"]


def test_environment():
    """Environment for the test processes. Real environment variables win over .env."""
    environment = dict(os.environ, DJANGO_DEBUG="True", DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,testserver",
                       PYTHONUTF8="1", NO_COLOR="1")
    if not (PROJECT_FOLDER / ".env").exists():
        environment.setdefault("DJANGO_SECRET_KEY", "test-only-not-a-real-secret")
    return environment


def copy_built_reports_app(log_file):
    """Put the built React app where Django serves it."""
    built_folder = FRONTEND_FOLDER / "dist"
    template_folder = PROJECT_FOLDER / "templates" / "ops_reports"
    asset_folder = PROJECT_FOLDER / "static" / "ops_reports" / "assets"
    template_folder.mkdir(parents=True, exist_ok=True)
    asset_folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(built_folder / "index.html", template_folder / "index.html")
    for asset in (built_folder / "assets").iterdir():
        shutil.copy2(asset, asset_folder / asset.name)
    log_file.write("Built reports app copied to templates/ and static/.\n")


def run_command(command, folder, log_file):
    subprocess.run(command, cwd=folder, env=test_environment(), stdout=log_file, stderr=subprocess.STDOUT, check=True)


def build_steps():
    """(name, action) pairs in the order they run. An action raises when its step fails."""
    npm = shutil.which("npm")
    if npm is None:
        raise SystemExit("npm was not found. Install Node.js 22 or newer, then run this again.")
    steps = []
    if not (FRONTEND_FOLDER / "node_modules" / "vitest").exists():
        steps.append(("Install frontend packages", lambda log: run_command([npm, "ci"], FRONTEND_FOLDER, log)))
    steps += [
        ("React tests", lambda log: run_command([npm, "test"], FRONTEND_FOLDER, log)),
        ("Build reports app", lambda log: run_command([npm, "run", "build"], FRONTEND_FOLDER, log)),
        ("Copy built app", copy_built_reports_app),
        ("Django and browser tests",
         lambda log: run_command([sys.executable, "manage.py", "test", *DJANGO_TEST_LABELS, "--verbosity", "2", "--noinput"], PROJECT_FOLDER, log)),
    ]
    return steps


def test_count_in(log_text):
    """'12 tests' from a Vitest or Django log, or an empty string."""
    found = re.search(r"Ran (\d+) tests?", log_text) or re.search(r"Tests\s+.*?\((\d+)\)", log_text)
    return f"{found.group(1)} tests" if found else ""


def main():
    report_folder = PROJECT_FOLDER / "test-reports" / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    report_folder.mkdir(parents=True)
    result_rows = []
    build_failed = False
    for number, (name, action) in enumerate(build_steps(), start=1):
        log_path = report_folder / f"{number}-{name.lower().replace(' ', '-')}.log"
        # Django tests still run after a React failure, but not against a missing or stale build
        if build_failed and name in ("Copy built app", "Django and browser tests"):
            result_rows.append((name, "SKIPPED", "", 0, ""))
            continue
        print(f"Running: {name} ...", flush=True)
        started = time.monotonic()
        status = "PASS"
        with log_path.open("w", encoding="utf-8") as log_file:
            try:
                action(log_file)
            except (subprocess.CalledProcessError, OSError) as error:
                status = "FAIL"
                log_file.write(f"\n{error}\n")
                build_failed = build_failed or name in ("Install frontend packages", "Build reports app", "Copy built app")
        seconds = round(time.monotonic() - started)
        log_text = log_path.read_text(encoding="utf-8", errors="replace")
        result_rows.append((name, status, test_count_in(log_text), seconds, log_path.name))
        print(f"  {status} ({seconds}s)", flush=True)

    all_passed = all(row[1] == "PASS" for row in result_rows)
    report_lines = [
        f"# Test report: {'PASS' if all_passed else 'FAIL'}",
        "", f"Run on {datetime.now():%Y-%m-%d %H:%M}.", "",
        "| Step | Result | Tests | Seconds | Log |", "|---|---|---|---|---|",
        *[f"| {name} | {status} | {count} | {seconds} | {log_name} |" for name, status, count, seconds, log_name in result_rows],
        "", "Not run: cashier/test.py (needs cargo_list.xlsx).",
    ]
    report_path = report_folder / "report.md"
    report_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print(f"\n{'PASS' if all_passed else 'FAIL'}. Report: {report_path}")
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
