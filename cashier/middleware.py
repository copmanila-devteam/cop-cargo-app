from django.shortcuts import render
from ops_reports.maintenance import MAINTENANCE_WINDOW_HOURS, current_maintenance_state


# Outside hosts the pages load scripts, styles, fonts and pictures from. A new one must be added here,
# or the browser refuses to load it.
SCRIPT_HOSTS = 'https://code.jquery.com https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://cdn.datatables.net https://unpkg.com'
STYLE_HOSTS = SCRIPT_HOSTS + ' https://fonts.googleapis.com https://maxst.icons8.com'
FONT_HOSTS = 'https://fonts.gstatic.com https://cdn.jsdelivr.net https://cdnjs.cloudflare.com https://maxst.icons8.com'
IMAGE_HOSTS = 'https://cop-cargo.com https://via.placeholder.com https://cdn.datatables.net'
# The service worker downloads the same files itself, which the browser counts as a connection.
CONNECT_HOSTS = STYLE_HOSTS + ' https://fonts.gstatic.com'

# 'unsafe-inline' stays because the classic pages keep scripts, styles and click handlers inside the HTML.
CONTENT_SECURITY_POLICY = '; '.join([
    "default-src 'self'",
    f"script-src 'self' 'unsafe-inline' {SCRIPT_HOSTS}",
    f"style-src 'self' 'unsafe-inline' {STYLE_HOSTS}",
    f"font-src 'self' data: {FONT_HOSTS}",
    f"img-src 'self' data: blob: {IMAGE_HOSTS}",
    f"connect-src 'self' data: blob: {CONNECT_HOSTS}",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'self'",
])
# 1.24.84: the Accounting page is built by Vue from its own HTML, which needs 'unsafe-eval'. Only that page gets it.
EVAL_PAGE_PREFIX = '/accounting/'
EVAL_PAGE_CONTENT_SECURITY_POLICY = CONTENT_SECURITY_POLICY.replace("script-src 'self'", "script-src 'self' 'unsafe-eval'")

# Device features no CarGO page uses. Taking a photo through a file field still works.
PERMISSIONS_POLICY = 'camera=(), microphone=(), geolocation=(), payment=(), usb=()'


class SecurityHeadersMiddleware:
    """Add the two security headers Django 5.2 does not set itself."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        needs_eval = request.path.startswith(EVAL_PAGE_PREFIX)
        content_security_policy = EVAL_PAGE_CONTENT_SECURITY_POLICY if needs_eval else CONTENT_SECURITY_POLICY
        response.headers.setdefault('Content-Security-Policy', content_security_policy)
        response.headers.setdefault('Permissions-Policy', PERMISSIONS_POLICY)
        return response


class MaintenanceModeMiddleware:
    """Return a 503 page when maintenance mode is on, except for System Admins (superusers).

    - Only superusers bypass maintenance mode; other staff, Admin and Management users see the page
    - All other users see the 503 maintenance page
    - Static files and admin are still accessible
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Only the System Admin (superuser) bypasses maintenance mode
        if request.user.is_authenticated and request.user.is_superuser:
            return self.get_response(request)

        # Skip for admin URLs
        if request.path.startswith('/admin/'):
            return self.get_response(request)

        # Skip for static/media files
        if request.path.startswith('/static/') or request.path.startswith('/media/'):
            return self.get_response(request)

        # Skip for health check endpoints
        if request.path in ('/health/', '/ready/', '/healthz/'):
            return self.get_response(request)

        # Check maintenance mode (switched on the Django admin page, or by MAINTENANCE_MODE in settings.py)
        maintenance_state = current_maintenance_state()
        if maintenance_state['enabled']:
            return render(request, 'error_pages/503_page.html', {
                'maintenance_message': maintenance_state['message'],
                'maintenance_expected_back': maintenance_state['expected_back'],
                'maintenance_window_hours': MAINTENANCE_WINDOW_HOURS,
            }, status=503)

        return self.get_response(request)


class HideJsonFromBrowserMiddleware:
    """Keep the JSON API out of the address bar.

    The pages load their data with fetch(), so a JSON response opened directly as a page
    (typing /api/list/ or /cashier/5/details/ into the browser) gets the 404 page instead.
    Browsers mark a page load with Sec-Fetch-Mode: navigate; fetch() calls send cors/same-origin.

    This only stops casual viewing and caching. It is NOT access control: the data a page
    fetches is still visible to that signed-in user in DevTools, so every JSON view must
    still check the user's role and return only what that role needs.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        if not response.get('Content-Type', '').startswith('application/json'):
            return response

        # Personal data: never keep it in the browser cache or a shared proxy
        response['Cache-Control'] = 'no-store, private'

        # Only GET/HEAD: a POST already ran its changes, and those are CSRF-protected anyway
        is_page_load = (
            request.headers.get('Sec-Fetch-Mode') == 'navigate'
            or request.headers.get('Sec-Fetch-Dest') == 'document'
        )
        if request.method in ('GET', 'HEAD') and is_page_load:
            return render(request, 'error_pages/404_page.html', status=404)

        return response
