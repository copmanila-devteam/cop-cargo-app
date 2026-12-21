"""
Alerts that are worked out on the server so they can reach people who are not looking at the dashboard.

build_server_alerts()  -> the alerts that exist right now (pending trip approvals, pending account approvals, open issues)
deliver_alerts()       -> sends each alert once to the people who opted in by email, and once to the Teams channel

An alert is {id, category, campus, level, title, detail, link, count, when}. `when` is a ready-to-show date and time. The same alert (same id and same count on the
same day) is never sent twice to the same person.
"""
import logging
from html import escape
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, OperationalError, ProgrammingError, transaction
from django.db.models import Count, Max, Min
from django.utils import timezone

from Account.brevo_email import send_notification_email
from Account.models import UserType
from cashier.models import Cashier

from .email_buttons import button_html, login_first_url
from .models import AlertDelivery, EndpointCheck, Issue, NotificationPreference, TeamsAlertSetting
from .permissions import has_permission
from .teams_alerts import LEVEL_ORDER, build_alert_message, clean_send_times, post_to_teams

logger = logging.getLogger(__name__)

CATEGORIES = [
    {"code": "trip_approvals", "label": "Trip approvals"},
    {"code": "account_approvals", "label": "Account approvals"},
    {"code": "issues", "label": "Reported issues"},
    {"code": "endpoints", "label": "Endpoint checks"},  # 1.24.54
]
CATEGORY_CODES = {category["code"] for category in CATEGORIES}
LEVEL_CHOICES = ("info", "warn", "bad")
PENDING_TRIP_WINDOW_DAYS = 30
URGENT_AFTER_DAYS = 3
TABLE_ERRORS = (OperationalError, ProgrammingError)


def campus_label(name):
    return (name or "").removeprefix("Campus ").strip()


def plural(count, word):
    return f"{count} {word}{'' if count == 1 else 's'}"


def when_label(what_happened, moment):
    """'Latest booking: 20 Dec 2026, 09:40 AM' in portal time; empty when there is no moment to show."""
    if not moment:
        return ""
    return f"{what_happened}: {timezone.localtime(moment).strftime('%d %b %Y, %I:%M %p')}"


def build_server_alerts(today=None):
    today = today or timezone.localdate()
    alerts = []
    pending_trips = (
        Cashier.objects.filter(approved_by__isnull=True, rejected=False, date__gte=today - timedelta(days=PENDING_TRIP_WINDOW_DAYS))
        .values("campus__name").annotate(total=Count("id"), oldest=Min("date"), latest=Max("time_arrived")).order_by("campus__name")
    )
    for row in pending_trips:
        campus = campus_label(row["campus__name"])
        age_days = max(0, (today - row["oldest"]).days) if row["oldest"] else 0
        alerts.append({
            "id": f"trip_approvals:{campus}", "category": "trip_approvals", "campus": campus, "count": row["total"],
            "level": "bad" if age_days > URGENT_AFTER_DAYS else "warn",
            "title": f"{plural(row['total'], 'booking')} waiting for approval" + (f" at {campus}" if campus else ""),
            "detail": f"The oldest has waited {plural(age_days, 'day')}.", "link": "/reports/approvals/",
            "when": when_label("Latest booking", row["latest"]),
        })
    pending_accounts = (
        UserType.objects.filter(type="LE", is_active_leader=False, is_active=True)
        .values("campus__name").annotate(total=Count("id"), latest=Max("date_joined")).order_by("campus__name")
    )
    for row in pending_accounts:
        campus = campus_label(row["campus__name"])
        alerts.append({
            "id": f"account_approvals:{campus}", "category": "account_approvals", "campus": campus, "count": row["total"], "level": "warn",
            "title": f"{plural(row['total'], 'leader account')} waiting for approval" + (f" at {campus}" if campus else ""),
            "detail": "A new leader cannot book trips until a pastor approves the account.", "link": "/reports/approvals/",
            "when": when_label("Latest sign-up", row["latest"]),
        })
    open_issues = Issue.objects.filter(status="open").count()
    if open_issues:
        alerts.append({
            "id": "issues:open", "category": "issues", "campus": "", "count": open_issues, "level": "info",
            "title": f"{plural(open_issues, 'reported issue')} still open", "detail": "Open the Issues page to assign and resolve them.", "link": "/reports/issues/",
            "when": when_label("Latest report", Issue.objects.filter(status="open").aggregate(latest=Max("created_at"))["latest"]),
        })
    alerts.extend(endpoint_alerts())
    return alerts


def endpoint_alerts():
    """1.24.54: one urgent alert naming every checked address that did not answer."""
    try:
        not_answering = list(EndpointCheck.objects.filter(is_enabled=True, last_status="fail"))
    except TABLE_ERRORS:
        return []
    if not not_answering:
        return []
    return [{
        "id": "endpoints:down", "category": "endpoints", "campus": "", "count": len(not_answering), "level": "bad",
        "title": f"{plural(len(not_answering), 'endpoint')} not answering", "detail": ", ".join(endpoint.name for endpoint in not_answering)[:200],
        "link": "/reports/health/", "when": when_label("Last check", max(endpoint.last_checked_at for endpoint in not_answering)),
    }]


def person_may_receive(user, alert):
    """Whether this person's role and campus fit the alert, before their own choices are applied."""
    campus_locked = user.type in ("PTR", "FI") and not user.is_superuser
    if alert["category"] == "issues":
        return has_permission(user, "manage_issues")
    if alert["category"] == "endpoints":  # the people who may open System health
        return has_permission(user, "view_audit")
    allowed_by_role = has_permission(user, "approve_bookings" if alert["category"] == "trip_approvals" else "approve_accounts")
    if not (allowed_by_role or user.is_superuser or user.type in ("ADMIN", "MGMT")):
        return False
    if campus_locked and user.campus and alert["campus"] and campus_label(user.campus.name) != alert["campus"]:
        return False
    return True


def matches_preference(preference, alert):
    if preference.categories and alert["category"] not in preference.categories:
        return False
    if preference.campuses and alert["campus"] and alert["campus"] not in preference.campuses:
        return False
    return LEVEL_ORDER.get(alert["level"], 0) >= LEVEL_ORDER.get(preference.minimum_level, 0)


def delivery_key(alert, today):
    return f"{today.isoformat()}:{alert['id']}:{alert['count']}"[:200]


def remember_delivery(key, recipient, channel):
    """True the first time, False when this alert already went to this recipient."""
    try:
        with transaction.atomic():  # a savepoint, so a duplicate never breaks an outer transaction
            AlertDelivery.objects.create(key=key, recipient=recipient, channel=channel)
        return True
    except IntegrityError:
        return False


# "Mark as read" is kept per person in AlertDelivery with this channel, next to the email and Teams deliveries.
READ_CHANNEL = "read"
READ_MARKS_KEPT_DAYS = 14
MAX_KEYS_PER_REQUEST = 100
MAX_KEY_LENGTH = AlertDelivery._meta.get_field("key").max_length


def read_alert_keys(user):
    """Keys of the alerts this person marked as read lately. A key holds the day and the count, so an alert that changes is new again."""
    try:
        recent = timezone.now() - timedelta(days=READ_MARKS_KEPT_DAYS)
        return list(AlertDelivery.objects.filter(recipient=user.email, channel=READ_CHANNEL, sent_at__gte=recent).values_list("key", flat=True))
    except TABLE_ERRORS:
        return []


def mark_alerts_read(user, keys):
    """Remember each key once for this person. Unusable keys are skipped. Returns how many were newly marked."""
    usable_keys = [key for key in keys if isinstance(key, str) and 0 < len(key) <= MAX_KEY_LENGTH][:MAX_KEYS_PER_REQUEST]
    return sum(1 for key in dict.fromkeys(usable_keys) if remember_delivery(key, user.email, READ_CHANNEL))


def email_text(person_name, alerts, base_url):
    """Plain-text version: no links, the buttons are in the HTML version."""
    lines = [f"Hello {person_name},", "", "These items need a look in CarGO:", ""]
    for alert in alerts:
        lines.append(f"- {alert['title']}. {alert['detail']}")
    lines += ["", "Open CarGO and sign in to act on them.",
              "You get this email because you turned on email alerts. Change it any time on the Alerts page."]
    return "\n".join(lines)


def alert_button_filters(alert):
    """Open the page on everything still waiting (any date), filtered to the alert's campus when it has one."""
    filters = {"period": "all"}
    if alert.get("campus"):
        filters["fcampus"] = alert["campus"]
    return filters


def email_html(person_name, alerts, base_url):
    """HTML version: each alert gets a button that goes through the login page to the filtered page."""
    font = "font-family:Inter,Aptos,Calibri,Arial,sans-serif;font-size:11pt;color:#15211c;line-height:1.5"
    rows = "".join(
        f'<tr><td style="{font};padding:8px 0;border-bottom:1px solid #e5e7eb">'
        f"<b>{escape(alert['title'])}.</b> {escape(alert['detail'])}<br>"
        f"{button_html('Open in CarGO', login_first_url(base_url, alert['link'], alert_button_filters(alert)))}"
        "</td></tr>"
        for alert in alerts
    )
    return (
        f'<div style="{font}"><p style="{font}">Hello {escape(person_name)},</p>'
        f'<p style="{font}">These items need a look in CarGO:</p>'
        f'<table role="presentation" cellpadding="0" cellspacing="0" style="border-collapse:collapse;width:100%;max-width:640px">{rows}</table>'
        f'<p style="{font};color:#5b6474;font-size:10pt">You get this email because you turned on email alerts. '
        "Change it any time on the Alerts page.</p></div>"
    )


def teams_send_time_is_due(teams, now=None):
    """
    1.24.47: with no send times, every check may post. With send times, only the first check at or after each time may
    post, and that time is then marked as handled, also when there was nothing to say.
    """
    send_times = clean_send_times(teams.send_times)
    if not send_times:
        return True
    now = timezone.localtime(now or timezone.now())
    last_checked = timezone.localtime(teams.last_slot_checked_at) if teams.last_slot_checked_at else None
    for send_time in send_times:
        hour, minute = (int(number) for number in send_time.split(":"))
        send_moment = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if send_moment <= now and (last_checked is None or last_checked < send_moment):
            teams.last_slot_checked_at = now
            teams.save(update_fields=["last_slot_checked_at"])
            return True
    return False


def teams_setting_if_due(now=None):
    """The Teams settings when the automatic message may go out now, otherwise None."""
    try:
        teams = TeamsAlertSetting.objects.filter(pk=TeamsAlertSetting.SINGLE_ROW_ID).first()
        if teams and teams.is_enabled and teams.webhook_url and teams_send_time_is_due(teams, now):
            return teams
    except TABLE_ERRORS:
        pass
    return None


def deliver_alerts(alerts=None, today=None, base_url=None):
    """Send what is new. Returns {'emails': n, 'teams': n}."""
    today = today or timezone.localdate()
    alerts = build_server_alerts(today) if alerts is None else alerts
    base_url = (base_url or getattr(settings, "SITE_BASE_URL", "") or "https://cop-cargo.com").rstrip("/")
    sent = {"emails": 0, "teams": 0}
    teams = teams_setting_if_due()  # asked before the early return, so a quiet send time still counts as handled
    if not alerts:
        return sent
    try:
        preferences = list(NotificationPreference.objects.filter(email_enabled=True, user__is_active=True).select_related("user", "user__campus"))
    except TABLE_ERRORS:
        return sent
    for preference in preferences:
        user = preference.user
        if not user.email:
            continue
        fresh = []
        for alert in alerts:
            if person_may_receive(user, alert) and matches_preference(preference, alert) and remember_delivery(delivery_key(alert, today), user.email, "email"):
                fresh.append(alert)
        if not fresh:
            continue
        name = user.first_name or user.email
        if send_notification_email("CarGO: items waiting for you", email_text(name, fresh, base_url), [user.email], html_body=email_html(name, fresh, base_url)):
            sent["emails"] += 1
        else:  # not sent: forget it so the next run tries again
            AlertDelivery.objects.filter(key__in=[delivery_key(alert, today) for alert in fresh], recipient=user.email, channel="email").delete()
    if teams:
        minimum = LEVEL_ORDER.get(teams.minimum_level, 1)
        fresh = [alert for alert in alerts if LEVEL_ORDER.get(alert["level"], 0) >= minimum and remember_delivery(delivery_key(alert, today), "teams", "teams")]
        if fresh:
            result = post_to_teams(teams.webhook_url, build_alert_message(fresh, today.isoformat(), f"{base_url}/reports/alerts/"))
            teams.last_sent_at = timezone.now()
            teams.last_result = result.message[:200]
            teams.save(update_fields=["last_sent_at", "last_result"])
            if result.is_ok:
                sent["teams"] = 1
            else:
                AlertDelivery.objects.filter(key__in=[delivery_key(alert, today) for alert in fresh], recipient="teams", channel="teams").delete()
    return sent
