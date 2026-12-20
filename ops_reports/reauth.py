"""
Password re-confirmation for critical pages (user permissions, data lists, backups, fare changes).

Signing in again unlocks them for REAUTH_WINDOW_SECONDS. The time is kept in the person's session, so a stolen or
left-open browser tab cannot change them after the window has closed. Wrong passwords are limited per person.
"""
import json
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

REAUTH_SESSION_KEY = "ops_reauth_at"
REAUTH_WINDOW_SECONDS = 15 * 60
MAX_WRONG_PASSWORDS = 5
LOCK_SECONDS = 15 * 60


def seconds_left(request):
    """How long the unlock still lasts, 0 when it has run out or never happened."""
    unlocked_at = request.session.get(REAUTH_SESSION_KEY)
    if not unlocked_at:
        return 0
    return max(0, int(REAUTH_WINDOW_SECONDS - (timezone.now().timestamp() - unlocked_at)))


def require_recent_reauth(view):
    """Answers 403 with reauth_required so the page can ask for the password and then repeat the call."""
    @wraps(view)
    def guarded(request, *args, **kwargs):
        if seconds_left(request) <= 0:
            return JsonResponse({"error": "Enter your password to open this page.", "reauth_required": True}, status=403)
        return view(request, *args, **kwargs)
    return guarded


def _attempt_key(user):
    return f"ops-reauth-wrong:{user.pk}"


def wrong_password_response(request, password):
    """
    Checks the signed-in person's password for one critical action (unlocking a page, deleting a record).
    Returns None when it is right, otherwise the answer to send. Wrong passwords are counted per person and lock for 15 minutes.
    """
    wrong_count = cache.get(_attempt_key(request.user), 0)
    if wrong_count >= MAX_WRONG_PASSWORDS:
        return JsonResponse({"error": "Too many wrong passwords. Try again in 15 minutes."}, status=429)
    if not password or not request.user.check_password(password):
        cache.set(_attempt_key(request.user), wrong_count + 1, LOCK_SECONDS)
        return JsonResponse({"error": "That password is not correct."}, status=400)
    cache.delete(_attempt_key(request.user))
    return None


@login_required(login_url="login-cargo")
@require_http_methods(["GET", "POST"])
def reauth_api(request):
    """GET: how long the unlock lasts. POST {password}: check it and unlock for 15 minutes."""
    if request.method == "GET":
        return JsonResponse({"seconds_left": seconds_left(request), "window_seconds": REAUTH_WINDOW_SECONDS})
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        body = {}
    password = str(body.get("password") or "") if isinstance(body, dict) else ""
    refusal = wrong_password_response(request, password)
    if refusal:
        return refusal
    request.session[REAUTH_SESSION_KEY] = timezone.now().timestamp()
    return JsonResponse({"seconds_left": REAUTH_WINDOW_SECONDS, "window_seconds": REAUTH_WINDOW_SECONDS})
