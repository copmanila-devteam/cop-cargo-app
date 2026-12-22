"""
1.24.72: the .env values the System Admin may change on the Settings page, without a restart.

Only the keys listed here can be changed (the Brevo API key has its own write-only box, see brevo_key.py).
Secrets (secret key, database), debug, allowed hosts,
CSRF origins, the site address used in emailed links and server folder paths stay in the server's .env file.
"""
import re
from email.utils import parseaddr
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import OperationalError, ProgrammingError


def whole_number(lowest, highest, off_allowed=False):
    def read(text):
        if not re.fullmatch(r"[0-9]{1,6}", text):
            raise ValueError("Type a whole number.")
        number = int(text)
        if off_allowed and number == 0:
            return number
        if not lowest <= number <= highest:
            raise ValueError(f"Choose from {lowest} to {highest}" + (", or 0 for off." if off_allowed else "."))
        return number
    return read


def sender_address(text):
    if "\n" in text or "\r" in text:
        raise ValueError("Keep the sender on one line.")
    try:
        validate_email(parseaddr(text)[1])
    except ValidationError:
        raise ValueError("Type an email address, for example CarGO <no-reply@cop-cargo.com>.")
    return text


def web_address(text):
    parts = urlsplit(text)
    if parts.scheme != "https" or not parts.netloc or any(character in text for character in " \"'<>"):
        raise ValueError("Type a full address that starts with https://")
    return text


# key: (label, help, "number" or "text", reader that checks a typed value)
EDITABLE_SETTINGS = {
    "API_CHECK_SECONDS": ("API check, seconds", "How often the server checks its APIs. 0 switches the timer off.", "number", whole_number(10, 3600, off_allowed=True)),
    "ALERT_CHECK_MINUTES": ("Alert check, minutes", "How often email and Teams alerts are sent.", "number", whole_number(1, 1440)),
    "ENDPOINT_CHECK_MINUTES": ("Address check, minutes", "How old a saved address result may be. Checked during the alert check.", "number", whole_number(1, 1440)),
    "BACKUP_INTERVAL_MINUTES": ("Automatic backup, minutes", "Time between automatic database backups.", "number", whole_number(5, 1440)),
    "BACKUP_KEEP_HOURLY": ("Automatic backups kept", "Older automatic backups are deleted. Lowering this deletes files at the next backup.", "number", whole_number(1, 1000)),
    "DEFAULT_FROM_EMAIL": ("Email sender", "The address must be verified in Brevo, or emails fail.", "text", sender_address),
    "IT_REQUEST_FORM_URL": ("IT request form address", "Where Raise a Ticket to IT opens.", "text", web_address),
}


def saved_values():
    """The changed values, or nothing while the database update has not run."""
    from .models import ServerSetting

    try:
        return {setting.key: setting.value for setting in ServerSetting.objects.filter(key__in=EDITABLE_SETTINGS)}
    except (OperationalError, ProgrammingError):
        return {}


def setting_value(key):
    """The value in force: the Settings page first, then settings.py (.env)."""
    *_unused, read = EDITABLE_SETTINGS[key]
    saved = saved_values().get(key)
    if saved is not None:
        try:
            return read(saved)
        except ValueError:
            pass  # a value edited by hand in the database; fall back to the server's own
    return getattr(settings, key)
