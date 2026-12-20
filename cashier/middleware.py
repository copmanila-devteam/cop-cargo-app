from django.shortcuts import render
from ops_reports.maintenance import MAINTENANCE_WINDOW_HOURS, current_maintenance_state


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
