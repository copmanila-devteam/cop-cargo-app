"""
Sign-in analytics for the System Admin: who signed in last, on what device and browser, how, and who keeps failing.

Every sign-in try is one LoginAttempt row (written in audit.py). Rows are kept for SIGN_INS_KEPT_DAYS and then deleted.
The page shows addresses and devices, which is personal data, so it follows the "view_audit" permission like the audit log.
"""
from collections import Counter
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

from Account.models import UserType

from .models import LoginAttempt

SIGN_INS_KEPT_DAYS = 365
RECENT_DAYS = 30
LATEST_TRIES_SHOWN = 100
METHOD_NAMES = {"password": "Email and password"}
PRUNE_FLAG_KEY = "ops-sign-ins-pruned"
PRUNE_EVERY_SECONDS = 24 * 60 * 60
# Checked in order: a browser built on Chrome also says "Chrome" and "Safari", so the specific names come first.
BROWSER_MARKS = (("Edg", "Edge"), ("OPR/", "Opera"), ("SamsungBrowser", "Samsung Internet"), ("Firefox", "Firefox"), ("FxiOS", "Firefox"), ("CriOS", "Chrome"), ("Chrome", "Chrome"), ("Safari", "Safari"))
SYSTEM_MARKS = (("Windows", "Windows"), ("Android", "Android"), ("iPhone", "iPhone"), ("iPad", "iPad"), ("Mac OS X", "Mac"), ("CrOS", "Chromebook"), ("Linux", "Linux"))


def describe_browser(user_agent):
    """{"browser": "Chrome", "system": "Android", "device": "Phone", "label": "Chrome on Android"} from the browser's own description."""
    user_agent = user_agent or ""
    if not user_agent:
        return {"browser": "", "system": "", "device": "", "label": "Not recorded"}
    browser = next((name for mark, name in BROWSER_MARKS if mark in user_agent), "Other browser")
    system = next((name for mark, name in SYSTEM_MARKS if mark in user_agent), "Other system")
    if "iPad" in user_agent or "Tablet" in user_agent or ("Android" in user_agent and "Mobile" not in user_agent):
        device = "Tablet"
    elif "Mobi" in user_agent or "iPhone" in user_agent or "Android" in user_agent:
        device = "Phone"
    else:
        device = "Computer"
    return {"browser": browser, "system": system, "device": device, "label": f"{browser} on {system}"}


def method_name(method_code):
    return METHOD_NAMES.get(method_code or "password", method_code)


def delete_old_sign_ins(now=None):
    """Deletes tries older than a year. Returns how many rows went."""
    now = now or timezone.now()
    deleted_count, _details = LoginAttempt.objects.filter(at__lt=now - timedelta(days=SIGN_INS_KEPT_DAYS)).delete()
    return deleted_count


def delete_old_sign_ins_once_a_day():
    """Called after a sign-in is recorded, so no scheduled job is needed. The cache flag keeps it to one run a day."""
    if cache.add(PRUNE_FLAG_KEY, True, PRUNE_EVERY_SECONDS):
        delete_old_sign_ins()


def local_time_text(moment):
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M") if moment else ""


def person_name(user):
    return f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email


def people_rows(now=None):
    """One row per account: the last sign-in and how it was made, and the counts of the last 30 days."""
    now = now or timezone.now()
    recent_since = now - timedelta(days=RECENT_DAYS)
    latest_success_by_email = {}
    successes_by_email, failures_by_email, last_failure_by_email = Counter(), Counter(), {}
    tries = LoginAttempt.objects.filter(at__gte=now - timedelta(days=SIGN_INS_KEPT_DAYS)).order_by("-at").values("email", "at", "success", "browser", "method")
    for one_try in tries.iterator():
        email = (one_try["email"] or "").lower()
        if one_try["success"]:
            latest_success_by_email.setdefault(email, one_try)
            if one_try["at"] >= recent_since:
                successes_by_email[email] += 1
        else:
            last_failure_by_email.setdefault(email, one_try["at"])
            if one_try["at"] >= recent_since:
                failures_by_email[email] += 1
    rows = []
    for user in UserType.objects.select_related("campus").order_by("first_name", "last_name", "email"):
        email = (user.email or "").lower()
        latest = latest_success_by_email.get(email)
        described = describe_browser(latest["browser"] if latest else "")
        rows.append({
            "id": user.pk, "name": person_name(user), "email": user.email, "role": "System Admin" if user.is_superuser else user.get_type_display(),
            "campus": getattr(user.campus, "name", "") or "", "is_active": user.is_active,
            # Accounts that signed in before this release have only Django's own last sign-in time.
            "last_sign_in": local_time_text(latest["at"] if latest else user.last_login),
            "device": described["device"], "browser": described["label"] if latest else "Not recorded",
            "method": method_name(latest["method"]) if latest else "",
            "sign_ins_30_days": successes_by_email[email], "failed_30_days": failures_by_email[email],
            "last_failed": local_time_text(last_failure_by_email.get(email)),
        })
    return rows


def latest_tries():
    """The newest sign-in tries, successful or not, for spotting someone locked out or an address guessing passwords."""
    tries = []
    for one_try in LoginAttempt.objects.order_by("-at")[:LATEST_TRIES_SHOWN]:
        described = describe_browser(one_try.browser)
        tries.append({
            "id": one_try.pk, "when": local_time_text(one_try.at), "email": one_try.email, "succeeded": one_try.success,
            "device": described["device"], "browser": described["label"], "address": one_try.ip or "", "method": method_name(one_try.method),
        })
    return tries
