"""Emails sent to CarGO leaders: welcome after self-registration and a set-password link after an admin creates the account."""
from django.contrib.auth.tokens import default_token_generator
from django.template.loader import render_to_string
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .brevo_email import send_notification_email


def build_password_setup_link(user, base_url):
    """Return the one-time password link. It reuses Django's reset confirm view and expires with PASSWORD_RESET_TIMEOUT."""
    encoded_user_id = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    return f"{base_url.rstrip('/')}/reset/{encoded_user_id}/{token}/"


def send_welcome_email(user, base_url):
    """Confirm a leader's self-registration. Returns True when Brevo accepted the email."""
    template_context = {'user': user, 'login_url': f"{base_url.rstrip('/')}/login/"}
    text_body = render_to_string('Authentication/welcome_email.txt', template_context)
    html_body = render_to_string('Authentication/welcome_email.html', template_context)
    return send_notification_email('Welcome to CarGO', text_body, [user.email], html_body=html_body)


def send_password_setup_email(user, base_url):
    """Send a new admin-created leader a link to choose their password. Returns True when Brevo accepted the email."""
    template_context = {'user': user, 'setup_url': build_password_setup_link(user, base_url)}
    text_body = render_to_string('Authentication/password_setup_email.txt', template_context)
    html_body = render_to_string('Authentication/password_setup_email.html', template_context)
    return send_notification_email('Set up your CarGO password', text_body, [user.email], html_body=html_body)
