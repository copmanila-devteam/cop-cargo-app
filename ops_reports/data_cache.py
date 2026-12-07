"""
Short-lived server cache for the Operations Reports data.

Building the records means many database reads per trip (passengers, vouchers, remarks, photos), so the same
answer is kept for RECORDS_CACHE_SECONDS and shared by everyone with the same view of the data (same role and
campus). Saving or deleting a trip, its passengers, voucher, remarks or photos bumps the data version, which
makes the next request rebuild the records straight away instead of waiting for the time limit.

Django's default cache lives inside each server process. Another process only learns about a change when its
own copy expires, so the time limit is kept short.
"""
from django.core.cache import cache

RECORDS_CACHE_SECONDS = 60
DATA_VERSION_CACHE_KEY = "ops-reports-data-version"


def current_data_version() -> int:
    """The number that changes whenever cashier data changes in this process."""
    return cache.get_or_set(DATA_VERSION_CACHE_KEY, 1, None)


def bump_data_version(**_signal_arguments) -> None:
    """Makes every cached answer in this process out of date. Also used as a Django signal receiver."""
    try:
        cache.incr(DATA_VERSION_CACHE_KEY)
    except ValueError:
        cache.set(DATA_VERSION_CACHE_KEY, 2, None)


def viewer_scope_key(user) -> str:
    """People with the same role and campus see the same records, so they share one cache entry."""
    role = "superuser" if user.is_superuser else getattr(user, "type", "")
    campus = getattr(user, "campus", None)
    return f"{role}:{getattr(campus, 'pk', None)}"


def cache_key(prefix: str, user, *parts) -> str:
    return ":".join([prefix, str(current_data_version()), viewer_scope_key(user), *map(str, parts)])
