from django.conf import settings
from django.urls import reverse

from .release_notes_data import latest_release


def app_version(request):
    """
    Available to every template:
      {{ app_version }}            footer version
      {{ it_request_form_url }}    the IT request form (kept for pages that link to it directly)
      {{ report_issue_url }}       where "Report an issue" goes: inside CarGO for Leaders, the IT request form for everyone else
      {{ report_issue_is_in_app }} True when that link stays inside CarGO (so it opens in the same tab)
      {{ latest_release }}         newest release note, for the sign-in page banner
    """
    user = getattr(request, "user", None)
    is_leader = bool(user is not None and user.is_authenticated and getattr(user, "type", "") == "LE")
    return {
        "app_version": settings.APP_VERSION,
        "it_request_form_url": settings.IT_REQUEST_FORM_URL,
        "report_issue_url": reverse("report-issue") if is_leader else settings.IT_REQUEST_FORM_URL,
        "report_issue_is_in_app": is_leader,
        "latest_release": latest_release(),
    }
