"""
1.24.54: endpoint health checks.

Every ENDPOINT_CHECK_MINUTES (default 5) the scheduler opens each address in the EndpointCheck list and keeps
whether it answered, how fast, and when. System health shows the results; an address that does not answer raises an alert.
Only http and https addresses are opened, each with a short timeout, and the page text is never kept.
"""
import logging
import time
import urllib.error
import urllib.request
from .server_settings import setting_value
from datetime import timedelta
from urllib.parse import urlsplit

from django.conf import settings
from django.utils import timezone

from .models import EndpointCheck

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 10
SLOW_AFTER_MS = 3000
USER_AGENT = "CarGO-endpoint-check"
MAX_DETAIL_LENGTH = EndpointCheck._meta.get_field("last_detail").max_length


def minutes_between_checks():
    return max(1, int(setting_value("ENDPOINT_CHECK_MINUTES")))


def check_endpoint(endpoint):
    """Open one address, save the result on its row, and return the row."""
    started = time.monotonic()
    try:
        if urlsplit(endpoint.url).scheme not in ("http", "https"):
            raise ValueError("Only http and https addresses are checked.")
        request = urllib.request.Request(endpoint.url, headers={"User-Agent": USER_AGENT}, method="GET")
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status_code = response.status
            response.read(1024)  # enough to know the page really came back
        response_ms = int((time.monotonic() - started) * 1000)
        if response_ms > SLOW_AFTER_MS:
            status, detail = "warn", f"Answered {status_code} in {response_ms} ms, slower than {SLOW_AFTER_MS} ms."
        else:
            status, detail = "ok", f"Answered {status_code} in {response_ms} ms."
    except urllib.error.HTTPError as problem:
        response_ms = int((time.monotonic() - started) * 1000)
        status, detail = "fail", f"Answered with error {problem.code}."
    except Exception as problem:  # no connection, timeout, bad certificate, wrong address
        response_ms = None
        status, detail = "fail", f"No answer: {getattr(problem, 'reason', problem)}"
    endpoint.last_status, endpoint.last_detail = status, detail[:MAX_DETAIL_LENGTH]
    endpoint.last_response_ms, endpoint.last_checked_at = response_ms, timezone.now()
    endpoint.save(update_fields=["last_status", "last_detail", "last_response_ms", "last_checked_at"])
    return endpoint


def run_endpoint_checks(force=False):
    """Check every enabled address that is due (all of them with force). Returns how many were checked."""
    due_before = timezone.now() - timedelta(minutes=minutes_between_checks())
    checked_count = 0
    for endpoint in EndpointCheck.objects.filter(is_enabled=True):
        if force or endpoint.last_checked_at is None or endpoint.last_checked_at <= due_before:
            check_endpoint(endpoint)
            checked_count += 1
    return checked_count


def endpoint_health_rows():
    """One System health row for each enabled address, from the last saved result."""
    rows = []
    for endpoint in EndpointCheck.objects.filter(is_enabled=True):
        rows.append({
            "check": f"Endpoint: {endpoint.name}",
            "status": endpoint.last_status or "warn",
            "last_run": timezone.localtime(endpoint.last_checked_at).strftime("%Y-%m-%d %H:%M") if endpoint.last_checked_at else "",
            "detail": f"{endpoint.last_detail or 'Not checked yet.'} {endpoint.url}",
        })
    return rows
