"""
1.24.66: the portal's own APIs on System health, each asked as a Leader, a Pastor and a Cashier.

The view is called inside the server with an existing account of that role: no password is kept, nobody is signed in
(so sign-in history is untouched), only GET requests are made and the answer is thrown away after its state is read.
It does not test the network or the web server: the saved addresses (Endpoint checks) do that.
"""
import json
import logging
import time
from datetime import timedelta
from importlib import import_module
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import RequestFactory
from django.urls import resolve, reverse
from django.utils import timezone

logger = logging.getLogger(__name__)

SLOW_AFTER_MS = 3000
CHECKED_ROLES = (("Leader", "LE"), ("Pastor", "PTR"), ("Cashier", "FI"))
# name shown, address name, address arguments, whether the account's campus is asked for
API_ENDPOINTS = (
    ("Get campuses", "get-campuses", {}, False),
    ("Get schedules", "get_schedules", {}, True),
    ("Pending approvals", "cashier_api_list", {}, False),
    ("Leader accounts", "accounts_api_list", {}, False),
    ("Approved bookings", "cashier-campus-list", {"campus_id": 0}, False),
)


def account_for(role_type):
    """The longest-standing active account of this role that has a campus, or None."""
    accounts = get_user_model().objects.filter(type=role_type, is_active=True, campus__isnull=False)
    if role_type == "LE":
        accounts = accounts.filter(is_active_leader=True)
    return accounts.order_by("pk").first()


def ask_as(account, url_name, address_arguments, asks_for_campus):
    """One call. Returns (state, milliseconds) where state is "ok", "refused" or "error"."""
    path = reverse(url_name, kwargs=address_arguments)
    query = {"campus_id": account.campus_id} if asks_for_campus else {}
    host = urlsplit(getattr(settings, "SITE_BASE_URL", "") or "").hostname or "localhost"
    request = RequestFactory(SERVER_NAME=host).get(path, query, HTTP_X_REQUESTED_WITH="XMLHttpRequest", secure=True)
    request.user = account
    request.session = import_module(settings.SESSION_ENGINE).SessionStore()  # empty and never saved
    match = resolve(path)
    started = time.monotonic()
    try:
        response = match.func(request, *match.args, **match.kwargs)
        if response.status_code in (301, 302, 401, 403):
            state = "refused"
        elif response.status_code != 200:
            state = "error"
        else:
            body = json.loads(response.content)
            said_error = isinstance(body, dict) and str(body.get("status", body.get("Status", ""))).lower() == "error"
            state = "error" if said_error else "ok"
    except Exception:  # a broken view or an answer that is not JSON
        logger.warning("API check failed: %s", url_name, exc_info=True)
        state = "error"
    return state, int((time.monotonic() - started) * 1000)


def api_health_rows():
    """One System health row for each API."""
    accounts = [(role_name, account_for(role_type)) for role_name, role_type in CHECKED_ROLES]
    checked_at = timezone.localtime(timezone.now()).strftime("%Y-%m-%d %H:%M")
    rows = []
    for name, url_name, address_arguments, asks_for_campus in API_ENDPOINTS:
        answers, states, slowest_ms = [], [], 0
        for role_name, account in accounts:
            if account is None:
                answers.append(f"{role_name}: no account to check with")
                continue
            state, response_ms = ask_as(account, url_name, address_arguments, asks_for_campus)
            states.append(state)
            slowest_ms = max(slowest_ms, response_ms)
            wording = {"ok": f"JSON OK ({response_ms} ms)", "refused": "not this account's API", "error": "error"}[state]
            answers.append(f"{role_name}: {wording}")
        if "error" in states:
            status = "fail"
        elif not states:
            status = "warn"
        elif "ok" not in states:
            status = "fail"
            answers.append("No account can read it")
        else:
            status = "warn" if slowest_ms > SLOW_AFTER_MS else "ok"
        path = reverse(url_name, kwargs=address_arguments)
        rows.append({"check": f"API: {name}", "status": status, "last_run": checked_at, "response_ms": slowest_ms,
                     "detail": f"{'. '.join(answers)}. {path}"})
    return rows


HISTORY_HOURS = 24
HISTORY_POINTS = 40
ALLOWED_SECONDS = (30, 60, 300)


def run_api_checks_if_due(every_seconds):
    """Checks every API and keeps the result, unless another page or process did so within the interval."""
    from .models import ApiCheckResult

    now = timezone.now()
    # five seconds of slack, so a timer that ticks slightly early still counts
    if ApiCheckResult.objects.filter(checked_at__gt=now - timedelta(seconds=max(1, every_seconds - 5))).exists():
        return False
    ApiCheckResult.objects.bulk_create([
        ApiCheckResult(check_name=row["check"], status=row["status"], response_ms=row["response_ms"],
                       detail=row["detail"][:500], checked_at=now)
        for row in api_health_rows()])
    ApiCheckResult.objects.filter(checked_at__lt=now - timedelta(hours=HISTORY_HOURS)).delete()
    return True


def api_history():
    """The newest results of each API, oldest first."""
    from .models import ApiCheckResult

    history = []
    for name, *_unused in API_ENDPOINTS:
        check_name = f"API: {name}"
        newest = list(ApiCheckResult.objects.filter(check_name=check_name).order_by("-checked_at")[:HISTORY_POINTS])
        history.append({"check": check_name, "points": [
            {"at": timezone.localtime(result.checked_at).strftime("%H:%M:%S"), "status": result.status,
             "response_ms": result.response_ms, "detail": result.detail}
            for result in reversed(newest)]})
    return history
