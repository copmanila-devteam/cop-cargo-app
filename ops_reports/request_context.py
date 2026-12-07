"""
Remembers the current web request for the length of that request, so signal handlers (audit log, sign-in
tracking) can tell who did something and from which address without every view passing it along.
"""
from contextvars import ContextVar

_current_request: ContextVar = ContextVar("ops_reports_current_request", default=None)


def current_request():
    return _current_request.get()


def client_ip_address(request):
    """The caller's address; behind a proxy the first X-Forwarded-For entry is the real caller."""
    if request is None:
        return None
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    address = forwarded_for.split(",")[0].strip() if forwarded_for else request.META.get("REMOTE_ADDR", "")
    return address or None


class CurrentRequestMiddleware:
    """Place after AuthenticationMiddleware in MIDDLEWARE."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        token = _current_request.set(request)
        try:
            return self.get_response(request)
        finally:
            _current_request.reset(token)
