"""Sends Alerts to a Microsoft Teams channel through a Teams webhook (an Incoming Webhook or a Workflows webhook).

Pure helpers with no database access: the link check, the message layout and the HTTP call, so each can be tested
alone. The webhook link is a secret (anyone holding it can post in the channel), so nothing here ever puts it in an
error message, and only a masked form of it is shown to people.
"""
import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit

from django.core.exceptions import ValidationError

# The only places a webhook link may point. Checking the host stops the portal from being used to call any other
# website (or the server's own network) with the System Admin's session.
ALLOWED_WEBHOOK_HOST_SUFFIXES = (".webhook.office.com", ".logic.azure.com", ".api.powerplatform.com")
ALLOWED_WEBHOOK_HOSTS = ("outlook.office.com",)

SEND_TIMEOUT_SECONDS = 10
MAX_ALERTS_PER_MESSAGE = 25
MAX_TITLE_LENGTH = 150
MAX_DETAIL_LENGTH = 300

# Alert levels from least to most serious. They match the levels the Alerts page uses.
LEVEL_ORDER = {"info": 0, "warn": 1, "bad": 2}
LEVEL_MARKERS = {"bad": "🔴", "warn": "🟠", "info": "🔵"}
LEVEL_NAMES = {"bad": "Urgent", "warn": "Needs attention", "info": "For your information"}


def _host_is_allowed(host: str) -> bool:
    return host in ALLOWED_WEBHOOK_HOSTS or host.endswith(ALLOWED_WEBHOOK_HOST_SUFFIXES)


def validate_teams_webhook_url(webhook_url: str) -> None:
    """Raise ValidationError unless this is an https link on a Microsoft Teams webhook address. An empty link is fine."""
    if not webhook_url:
        return
    try:
        parts = urlsplit(webhook_url)
        host = (parts.hostname or "").lower()
        parts.port  # noqa: B018 - reading it raises ValueError for a bad port
    except ValueError:
        raise ValidationError("That is not a valid web address.")
    if parts.scheme != "https":
        raise ValidationError("The Teams webhook link must start with https://")
    if parts.username or parts.password:
        raise ValidationError("The Teams webhook link cannot contain a user name or password.")
    if not _host_is_allowed(host):
        raise ValidationError("That does not look like a Microsoft Teams webhook link. Copy it from Teams (Workflows or Incoming Webhook).")


def mask_webhook_url(webhook_url: str) -> str:
    """Show where the link points without revealing the secret part: 'https://contoso.webhook.office.com/…'."""
    if not webhook_url:
        return ""
    parts = urlsplit(webhook_url)
    return f"{parts.scheme}://{parts.hostname}/…"


def _shorten(text, limit: int) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def alerts_at_or_above(alerts: list, minimum_level: str) -> list:
    """Keep the alerts whose level is the minimum or more serious. Unknown levels count as 'info'."""
    minimum_rank = LEVEL_ORDER.get(minimum_level, LEVEL_ORDER["warn"])
    return [alert for alert in alerts if LEVEL_ORDER.get(alert.get("level"), 0) >= minimum_rank]


def _card_message(card_body: list, portal_link: str = "") -> dict:
    """Wrap card content the way Teams webhooks expect: a message carrying one Adaptive Card."""
    card = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": card_body,
    }
    if portal_link:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "Open Alerts in the portal", "url": portal_link}]
    return {"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": card}]}


def build_alert_message(alerts: list, data_date: str, portal_link: str = "") -> dict:
    """The Teams message for a list of alerts (each {'level', 'title', 'detail'}), most serious first."""
    ranked_alerts = sorted(alerts[:MAX_ALERTS_PER_MESSAGE], key=lambda alert: -LEVEL_ORDER.get(alert.get("level"), 0))
    card_body = [
        {"type": "TextBlock", "text": "CarGO Alerts", "weight": "Bolder", "size": "Large", "wrap": True},
        {"type": "TextBlock", "text": f"{len(ranked_alerts)} item{'' if len(ranked_alerts) == 1 else 's'} need a look"
         + (f" · data as of {data_date}" if data_date else ""), "isSubtle": True, "spacing": "None", "wrap": True},
    ]
    for alert in ranked_alerts:
        marker = LEVEL_MARKERS.get(alert.get("level"), LEVEL_MARKERS["info"])
        card_body.append({"type": "TextBlock", "wrap": True, "spacing": "Medium",
                          "text": f"{marker} **{_shorten(alert.get('title'), MAX_TITLE_LENGTH)}**\n\n{_shorten(alert.get('detail'), MAX_DETAIL_LENGTH)}"})
    return _card_message(card_body, portal_link)


def build_test_message(sender_name: str, portal_link: str = "") -> dict:
    """A short message that proves the webhook works, without any real alert in it."""
    return _card_message([
        {"type": "TextBlock", "text": "CarGO Alerts: test message", "weight": "Bolder", "size": "Large", "wrap": True},
        {"type": "TextBlock", "wrap": True, "text": f"The Teams webhook is connected. Sent by {_shorten(sender_name, 80)}. No action needed."},
    ], portal_link)


@dataclass
class SendResult:
    is_ok: bool
    message: str


class _DoNotFollowRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect would send the message to an address we never checked, so a redirect counts as a failure."""

    def redirect_request(self, *args, **kwargs):
        return None


def post_to_teams(webhook_url: str, payload: dict) -> SendResult:
    """POST the message to Teams. Never raises, and never puts the webhook link in the answer."""
    try:
        validate_teams_webhook_url(webhook_url)
    except ValidationError as error:
        return SendResult(False, error.messages[0])
    request = urllib.request.Request(
        webhook_url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.build_opener(_DoNotFollowRedirects).open(request, timeout=SEND_TIMEOUT_SECONDS) as response:
            if 200 <= response.status < 300:
                return SendResult(True, "Sent to Teams.")
            return SendResult(False, f"Teams answered with status {response.status}.")
    except urllib.error.HTTPError as error:
        if error.code in (401, 403, 404):
            return SendResult(False, "Teams refused the link. It may have been deleted or expired; create a new one in Teams.")
        if error.code == 429:
            return SendResult(False, "Teams is limiting messages right now. Try again in a minute.")
        return SendResult(False, f"Teams answered with status {error.code}.")
    except (urllib.error.URLError, TimeoutError, OSError):
        return SendResult(False, "Could not reach Teams. Check the server's internet access and try again.")


# ---------- 1.24.47: send times ----------

MAX_SEND_TIMES = 12


def clean_send_times(value):
    """
    The times of day Teams gets its alerts, as a sorted list like ["08:00", "12:00", "17:00"].
    Takes a list or text split by commas or spaces. An empty answer means "as soon as an alert appears".
    Raises ValidationError with a plain message for a time that cannot be read.
    """
    from django.core.exceptions import ValidationError

    parts = value if isinstance(value, (list, tuple)) else str(value or "").replace(",", " ").split()
    times = set()
    for part in parts:
        text = str(part).strip()
        if not text:
            continue
        hour_text, separator, minute_text = text.partition(":")
        if not separator or not hour_text.isdigit() or not minute_text.isdigit() or len(minute_text) != 2 or int(hour_text) > 23 or int(minute_text) > 59:
            raise ValidationError(f'"{text}" is not a time. Write times like 08:00 or 17:30.')
        times.add(f"{int(hour_text):02d}:{minute_text}")
    if len(times) > MAX_SEND_TIMES:
        raise ValidationError(f"Keep to {MAX_SEND_TIMES} send times or fewer.")
    return sorted(times)
