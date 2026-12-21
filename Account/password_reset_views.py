"""Password reset request page with a limit on how many reset emails can be asked for."""
import hashlib

from django.contrib.auth import views as auth_views
from django.contrib.auth.forms import PasswordResetForm
from django.template import loader
from ops_reports.audit import record_email_sent, record_password_reset_complete, record_password_reset_request
from django.core.cache import cache
from django.http import HttpResponseRedirect

MAX_REQUESTS_PER_EMAIL = 3
MAX_REQUESTS_PER_ADDRESS = 20
LIMIT_WINDOW_SECONDS = 60 * 60


def _caller_address(request):
    """Behind the web server, the last X-Forwarded-For entry is the one it added itself; earlier ones can be faked."""
    forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR', '')
    return forwarded_for.split(',')[-1].strip() or request.META.get('REMOTE_ADDR', '')


def _is_over_limit(kind, value, maximum):
    """Count one request for this value and say whether it is past the maximum for the current window."""
    cache_key = f'password-reset:{kind}:{hashlib.sha256(value.encode()).hexdigest()}'
    cache.add(cache_key, 0, LIMIT_WINDOW_SECONDS)
    return cache.incr(cache_key) > maximum


class AuditedPasswordResetForm(PasswordResetForm):
    """1.24.42: the reset email is written to the audit log like every other email: who and what about, never the link."""

    def send_mail(self, subject_template_name, email_template_name, context, from_email, to_email, html_email_template_name=None):
        subject = "".join(loader.render_to_string(subject_template_name, context).splitlines())
        try:
            super().send_mail(subject_template_name, email_template_name, context, from_email, to_email, html_email_template_name)
        except Exception:
            record_email_sent(subject, [to_email], False)
            raise
        record_email_sent(subject, [to_email], True)


class ThrottledPasswordResetView(auth_views.PasswordResetView):
    form_class = AuditedPasswordResetForm

    def form_valid(self, form):
        record_password_reset_request(form.cleaned_data.get('email', ''))
        over_address_limit = _is_over_limit('address', _caller_address(self.request), MAX_REQUESTS_PER_ADDRESS)
        over_email_limit = _is_over_limit('email', form.cleaned_data['email'].lower(), MAX_REQUESTS_PER_EMAIL)
        if over_address_limit or over_email_limit:
            # Same answer as a normal request, so the page never reveals which addresses have accounts.
            return HttpResponseRedirect(self.get_success_url())
        return super().form_valid(form)


class AuditedPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    """Records a completed reset: the user's new password was set through a valid link."""

    def form_valid(self, form):
        response = super().form_valid(form)
        record_password_reset_complete(form.user)
        return response
