"""Writes an audit entry whenever the portal sends a file to download (Excel reports, backups)."""
import re

FILE_NAME_IN_HEADER = re.compile(r'filename="?([^";]+)"?')


class ExportAuditMiddleware:
    """
    Place after CurrentRequestMiddleware. Every answer that is a download ("Content-Disposition: attachment") by a
    signed-in person becomes one export_download entry, so new export pages are covered without changing them.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        disposition = response.get("Content-Disposition", "") if hasattr(response, "get") else ""
        user = getattr(request, "user", None)
        if response.status_code == 200 and disposition.lower().startswith("attachment") and getattr(user, "is_authenticated", False):
            from .audit import record_export

            found_name = FILE_NAME_IN_HEADER.search(disposition)
            record_export(user, found_name.group(1) if found_name else "", request.path)
        return response
