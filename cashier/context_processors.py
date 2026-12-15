from django.conf import settings


def app_version(request):
    """Makes {{ app_version }} and {{ it_request_form_url }} available to every template (footer and page actions)."""
    return {"app_version": settings.APP_VERSION, "it_request_form_url": settings.IT_REQUEST_FORM_URL}
