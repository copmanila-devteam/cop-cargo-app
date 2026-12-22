"""Send Django emails through the Brevo Transactional Email API (https://developers.brevo.com).

Django's own features (password reset, admin mails) use this automatically through EMAIL_BACKEND.
For notifications written in our own code, call `send_notification_email`.
"""
import base64
import json
import logging
import urllib.error
import urllib.request
from email.utils import parseaddr

from django.conf import settings

from ops_reports.server_settings import setting_value
from django.core.mail import EmailMultiAlternatives
from django.core.mail.backends.base import BaseEmailBackend
from django.core.mail.backends.console import EmailBackend as ConsoleEmailBackend

logger = logging.getLogger(__name__)

BREVO_SUCCESS_STATUS_CODES = (200, 201, 202)


class BrevoEmailError(Exception):
    """Raised when Brevo is not configured or refuses to send an email."""


def format_recipient_list(email_addresses):
    """Convert 'Name <a@b.com>' strings into Brevo's [{'email': ..., 'name': ...}] shape."""
    recipients = []
    for address in email_addresses:
        display_name, email_address = parseaddr(address)
        if not email_address:
            continue
        recipient = {'email': email_address}
        if display_name:
            recipient['name'] = display_name
        recipients.append(recipient)
    return recipients


def build_brevo_payload(email_message):
    """Translate a Django EmailMessage into the JSON body Brevo's /smtp/email endpoint expects."""
    from_email = email_message.from_email
    if not from_email or from_email == settings.DEFAULT_FROM_EMAIL:  # no sender of its own: use the Settings page
        from_email = setting_value('DEFAULT_FROM_EMAIL')
    sender_name, sender_email = parseaddr(from_email)
    sender = {'email': sender_email}
    if sender_name:
        sender['name'] = sender_name

    payload = {
        'sender': sender,
        'to': format_recipient_list(email_message.to),
        'subject': email_message.subject,
    }
    if email_message.cc:
        payload['cc'] = format_recipient_list(email_message.cc)
    if email_message.bcc:
        payload['bcc'] = format_recipient_list(email_message.bcc)
    if email_message.reply_to:
        payload['replyTo'] = format_recipient_list(email_message.reply_to)[0]

    html_body = next(
        (content for content, mimetype in getattr(email_message, 'alternatives', []) if mimetype == 'text/html'),
        None,
    )
    if email_message.content_subtype == 'html':
        html_body = email_message.body
    elif email_message.body:
        payload['textContent'] = email_message.body
    if html_body:
        payload['htmlContent'] = html_body
    elif 'textContent' not in payload:
        payload['textContent'] = ' '
    attachments = format_attachment_list(email_message.attachments)
    if attachments:
        payload['attachment'] = attachments
    return payload


def format_attachment_list(django_attachments):
    """Convert Django (filename, content, mimetype) attachments into Brevo's [{'name': ..., 'content': base64}] shape."""
    brevo_attachments = []
    for attachment in django_attachments or []:
        if not isinstance(attachment, tuple) or len(attachment) < 2 or not attachment[0]:
            continue
        file_name, file_content = attachment[0], attachment[1]
        if isinstance(file_content, str):
            file_content = file_content.encode('utf-8')
        brevo_attachments.append({'name': file_name, 'content': base64.b64encode(file_content).decode('ascii')})
    return brevo_attachments


class BrevoEmailBackend(BaseEmailBackend):
    """Django email backend that posts each message to the Brevo API."""

    def send_messages(self, email_messages):
        sent_count = 0
        for email_message in email_messages:
            try:
                self.send_one_message(email_message)
                sent_count += 1
            except BrevoEmailError:
                logger.exception('Brevo could not send "%s"', email_message.subject)
                if not self.fail_silently:
                    raise
        return sent_count

    def send_one_message(self, email_message):
        from ops_reports.brevo_key import brevo_api_key

        api_key = brevo_api_key()
        if not api_key:
            if settings.DEBUG:  # a local computer without a key prints the email instead of sending it
                ConsoleEmailBackend().send_messages([email_message])
                return
            raise BrevoEmailError('The Brevo API key is not set. Add it in Settings, or BREVO_API_KEY in the .env file.')
        if not email_message.recipients():
            return

        api_request = urllib.request.Request(
            settings.BREVO_API_URL,
            data=json.dumps(build_brevo_payload(email_message)).encode('utf-8'),
            headers={'api-key': api_key, 'accept': 'application/json', 'content-type': 'application/json'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(api_request, timeout=settings.BREVO_TIMEOUT_SECONDS) as api_response:
                if api_response.status not in BREVO_SUCCESS_STATUS_CODES:
                    raise BrevoEmailError(f'Brevo answered with status {api_response.status}.')
        except urllib.error.HTTPError as http_error:
            error_detail = http_error.read().decode('utf-8', errors='replace')
            raise BrevoEmailError(f'Brevo rejected the email ({http_error.code}): {error_detail}') from http_error
        except (urllib.error.URLError, TimeoutError) as connection_error:
            raise BrevoEmailError(f'Could not reach Brevo: {connection_error}') from connection_error


def send_notification_email(subject, text_body, recipient_emails, html_body=None, cc_emails=None, attachments=None, reply_to=None):
    """Send one notification email through the configured backend. Returns True when it was sent.

    attachments: optional list of (file_name, file_bytes, mimetype) tuples.
    """
    email_message = EmailMultiAlternatives(
        subject, text_body, settings.DEFAULT_FROM_EMAIL, list(recipient_emails),
        cc=list(cc_emails or []), reply_to=[reply_to] if reply_to else None,
    )
    if html_body:
        email_message.attach_alternative(html_body, 'text/html')
    for file_name, file_bytes, mimetype in attachments or []:
        email_message.attach(file_name, file_bytes, mimetype)
    try:
        was_sent = email_message.send() == 1
    except BrevoEmailError:
        was_sent = False
    # 1.24.24: who it went to and its subject go to the audit log (never the text). Logging cannot stop or fail the email.
    from ops_reports.audit import record_email_sent

    record_email_sent(subject, list(recipient_emails), was_sent)
    return was_sent
