"""
1.24.73: the Brevo API key can be replaced on the Settings page. It is write-only: stored encrypted
(the database is backed up), never sent back to the browser and never written to the audit log.
Without a saved key, BREVO_API_KEY from the server's .env file applies.
"""
import base64
import hashlib

from django.conf import settings
from django.db import OperationalError, ProgrammingError

from .models import ServerSetting

STORED_KEY_NAME = "BREVO_API_KEY"
LONGEST_KEY = 150  # keeps the encrypted text inside ServerSetting.value


def _cipher():
    from cryptography.fernet import Fernet

    digest = hashlib.sha256(b"cargo-brevo-key:" + settings.SECRET_KEY.encode("utf-8")).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def _page_key():
    """The key saved on the Settings page, or '' when there is none or SECRET_KEY has changed since."""
    try:
        stored = ServerSetting.objects.filter(key=STORED_KEY_NAME).first()
    except (OperationalError, ProgrammingError):
        return ""
    if stored is None:
        return ""
    from cryptography.fernet import InvalidToken

    try:
        return _cipher().decrypt(stored.value.encode("ascii")).decode("utf-8")
    except (InvalidToken, UnicodeError):
        return ""


def brevo_api_key():
    return _page_key() or settings.BREVO_API_KEY


def save_brevo_key(new_key, user):
    """Empty text removes the saved key."""
    if not new_key:
        ServerSetting.objects.filter(key=STORED_KEY_NAME).delete()
        return
    encrypted = _cipher().encrypt(new_key.encode("utf-8")).decode("ascii")
    ServerSetting.objects.update_or_create(key=STORED_KEY_NAME, defaults={"value": encrypted, "updated_by": user})


def brevo_key_status():
    """What the page may show: whether a key is set, where from and its last four characters."""
    page_key = _page_key()
    key = page_key or settings.BREVO_API_KEY
    return {"is_set": bool(key), "source": "page" if page_key else ("server" if key else ""),
            "ends_with": key[-4:] if len(key) >= 8 else ""}
