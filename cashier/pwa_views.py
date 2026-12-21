"""
1.24.38: what a phone or computer needs to install CarGO as an app.

The manifest and the service worker are served from the site root, because a service worker only controls the pages
under the folder it is served from, and the app should cover every page.
"""
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

APP_THEME_COLOUR = "#0a7d5a"
SERVICE_WORKER_FILE = Path(settings.BASE_DIR) / "static" / "js" / "service-worker.js"


@require_GET
@cache_control(max_age=3600, public=True)
def web_app_manifest(request):
    """The app's name, colours and icons. Opening the app starts on the sign-in address, which sends each person home."""
    manifest = {
        "name": "COP CarGO",
        "short_name": "CarGO",
        "description": "Trips, approvals and payouts for Cathedral of Praise CarGO.",
        "id": "/",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "orientation": "any",
        "background_color": "#ffffff",
        "theme_color": APP_THEME_COLOUR,
        "icons": [
            {"src": static("img/app-icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("img/app-icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": static("img/app-icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }
    return JsonResponse(manifest, content_type="application/manifest+json")


@require_GET
@cache_control(no_cache=True)
def service_worker(request):
    """The service worker script, served from the root so it may control every page."""
    response = HttpResponse(SERVICE_WORKER_FILE.read_text(encoding="utf-8"), content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/"
    return response


@require_GET
def offline_page(request):
    """Shown by the app when a page cannot be reached because there is no connection."""
    return render(request, "offline.html")
