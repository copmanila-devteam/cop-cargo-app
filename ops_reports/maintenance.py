"""Reads the maintenance switch for the middleware.

The switch lives in the database (ops_reports.MaintenanceSetting, edited in Django admin) so every Gunicorn worker
sees the same value. The answer is cached for a few seconds so normal requests do not query the database each time.
The old MAINTENANCE_MODE flag in settings.py still works: either one turns maintenance on.
"""
from django.conf import settings
from django.core.cache import cache

CACHE_KEY = "ops-maintenance-state"
CACHE_SECONDS = 10
# How long maintenance is expected to take when the System Admin leaves 'Expected back' blank
MAINTENANCE_WINDOW_HOURS = 3


def forget_cached_state():
    cache.delete(CACHE_KEY)


def default_expected_back(switched_on_at):
    """For example 'around 4:30 PM': the time the switch was last saved plus the maintenance window."""
    from datetime import timedelta
    from django.utils import timezone

    expected_time = timezone.localtime(switched_on_at + timedelta(hours=MAINTENANCE_WINDOW_HOURS))
    return "around " + expected_time.strftime("%I:%M %p").lstrip("0")


def current_maintenance_state():
    """Return {"enabled": bool, "message": str, "expected_back": str}. Never raises."""
    state = cache.get(CACHE_KEY)
    if state is not None:
        return state

    state = {"enabled": False, "message": "", "expected_back": ""}
    try:
        from .models import MaintenanceSetting
        setting = MaintenanceSetting.objects.filter(pk=MaintenanceSetting.SINGLE_ROW_ID).first()
        if setting is not None:
            expected_back = setting.expected_back
            if setting.is_enabled and not expected_back and setting.updated_at:
                expected_back = default_expected_back(setting.updated_at)
            state = {"enabled": setting.is_enabled, "message": setting.message, "expected_back": expected_back}
    except Exception:
        # The table does not exist yet (migration not applied) or the database is unreachable:
        # fall back to the settings.py flag instead of taking the site down.
        pass

    if getattr(settings, "MAINTENANCE_MODE", False):
        state = {**state, "enabled": True}
    cache.set(CACHE_KEY, state, CACHE_SECONDS)
    return state
