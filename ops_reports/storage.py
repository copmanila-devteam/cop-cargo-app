"""Private file storage for the reports app."""
import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage


class IssueScreenshotStorage(FileSystemStorage):
    """
    Screenshots sent with "Report a problem". They can show member names and amounts, so they are kept outside MEDIA_ROOT
    and have no public address. issues_views.issue_screenshot serves them after checking who asks.
    The folder is read from settings each time, so tests can point it at a temporary folder.
    """

    @property
    def base_location(self):
        return settings.ISSUE_SCREENSHOT_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)
