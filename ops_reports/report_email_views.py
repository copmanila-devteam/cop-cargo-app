"""
Weekly report email: sends the management report built on the Email draft page through Brevo.

POST /reports/api/report-email/send/
     {subject, html_body, text_body, to: [emails], cc: [emails],
      ops_brief_png: base64 (attached), ops_brief_name, summary_png: base64 (shown in the body)}
     -> {ok, message}
GET  /reports/brief/<token>.png  -> the summary picture shown inside a sent email

Brevo cannot embed pictures in the email body (no inline/CID images), so the summary picture is saved
under a long random name and the email points to it. The name cannot be guessed, and files expire.

The page builds the email and the Ops Brief picture in the browser; this view only checks and sends them.
"""
import base64
import binascii
import json
import re
import secrets
import time
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.http import require_POST

from Account.brevo_email import send_notification_email

from .brevo_key import brevo_api_key
from .audit import record_audit
from .permissions import has_permission

MAX_RECIPIENTS = 30
MAX_SUBJECT_LENGTH = 200
MAX_HTML_BODY_BYTES = 500_000
MAX_OPS_BRIEF_BYTES = 3_000_000
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
SUMMARY_IMAGE_PLACEHOLDER = "__CARGO_SUMMARY_IMAGE__"
SUMMARY_IMAGE_FOLDER = "report_briefs"
SUMMARY_IMAGE_KEEP_DAYS = 90
SUMMARY_TOKEN_PATTERN = re.compile(r"^[A-Za-z0-9_-]{32,64}$")
SAFE_FILE_NAME = re.compile(r"[^A-Za-z0-9 ._-]")
# The body can be edited on the page before sending, so anything that runs code is removed before it reaches anyone's inbox.
DANGEROUS_BLOCKS = re.compile(r"<\s*(script|style|iframe|object|embed|form|meta|link|base)\b.*?(<\s*/\s*\1\s*>|$)", re.IGNORECASE | re.DOTALL)
DANGEROUS_SINGLE_TAGS = re.compile(r"<\s*/?\s*(script|style|iframe|object|embed|form|input|button|meta|link|base)\b[^>]*>", re.IGNORECASE)
EVENT_HANDLER_ATTRIBUTES = re.compile(r"\s+on[a-z]+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
SCRIPT_URLS = re.compile(r"(href|src)\s*=\s*([\"']?)\s*(javascript|vbscript|data:text/html)[^\"'>\s]*\2", re.IGNORECASE)


def remove_active_content(html_body):
    """Strip scripts, frames, forms, on*= handlers and javascript: links from an email body."""
    cleaned = DANGEROUS_BLOCKS.sub("", html_body)
    cleaned = DANGEROUS_SINGLE_TAGS.sub("", cleaned)
    cleaned = EVENT_HANDLER_ATTRIBUTES.sub("", cleaned)
    return SCRIPT_URLS.sub(r'\1="#"', cleaned)


def read_json_body(request):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def clean_email_list(raw_addresses, field_label):
    """Return (addresses, error). Accepts a list or a ';'/','-separated string."""
    if isinstance(raw_addresses, str):
        raw_addresses = re.split(r"[;,]", raw_addresses)
    if not isinstance(raw_addresses, list):
        return None, f"{field_label} must be a list of email addresses."
    addresses = []
    for raw_address in raw_addresses:
        address = str(raw_address or "").strip()
        if not address:
            continue
        try:
            validate_email(address)
        except ValidationError:
            return None, f'"{address[:60]}" in {field_label} is not an email address.'
        if address.lower() not in (existing.lower() for existing in addresses):
            addresses.append(address)
    return addresses, None


def summary_image_folder() -> Path:
    folder = Path(settings.MEDIA_ROOT) / SUMMARY_IMAGE_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def save_summary_image(png_bytes) -> str:
    """Save the picture under an unguessable name and return that name (the token)."""
    token = secrets.token_urlsafe(32)
    (summary_image_folder() / f"{token}.png").write_bytes(png_bytes)
    return token


def remove_expired_summary_images():
    oldest_allowed = time.time() - SUMMARY_IMAGE_KEEP_DAYS * 86400
    for image_path in summary_image_folder().glob("*.png"):
        if image_path.stat().st_mtime < oldest_allowed:
            image_path.unlink(missing_ok=True)


def summary_image(request, token):
    """Public on purpose: mail apps fetch the picture without signing in. Only exact, unexpired tokens work."""
    if not SUMMARY_TOKEN_PATTERN.match(token):
        raise Http404
    image_path = summary_image_folder() / f"{token}.png"
    if not image_path.is_file() or image_path.stat().st_mtime < time.time() - SUMMARY_IMAGE_KEEP_DAYS * 86400:
        raise Http404
    response = FileResponse(image_path.open("rb"), content_type="image/png")
    response["Cache-Control"] = "private, max-age=86400"
    response["X-Robots-Tag"] = "noindex"
    return response


def decode_ops_brief(encoded_png):
    """Return (png_bytes, error). Empty input means no attachment."""
    if not encoded_png:
        return None, None
    if not isinstance(encoded_png, str):
        return None, "The Ops Brief picture is not valid."
    encoded_png = encoded_png.split(",", 1)[-1]  # allow a data: URL
    try:
        png_bytes = base64.b64decode(encoded_png, validate=True)
    except (binascii.Error, ValueError):
        return None, "The Ops Brief picture is not valid."
    if not png_bytes.startswith(PNG_SIGNATURE):
        return None, "The Ops Brief picture must be a PNG."
    if len(png_bytes) > MAX_OPS_BRIEF_BYTES:
        return None, "The Ops Brief picture is too large."
    return png_bytes, None


def safe_file_name(raw_name):
    file_name = SAFE_FILE_NAME.sub("", str(raw_name or "")).strip() or "CarGo Ops Brief"
    return file_name if file_name.lower().endswith(".png") else f"{file_name}.png"


@login_required(login_url="login-cargo")
@require_POST
def send_report_email_api(request):
    if not has_permission(request.user, "send_report_email"):
        return JsonResponse({"error": "You are not allowed to send the report email."}, status=403)
    if not brevo_api_key():
        return JsonResponse({"error": "Brevo is not set up. Add the key in Settings, or BREVO_API_KEY in the .env file."}, status=503)
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the email as JSON."}, status=400)

    subject = str(body.get("subject") or "").strip()[:MAX_SUBJECT_LENGTH]
    html_body = remove_active_content(str(body.get("html_body") or ""))
    text_body = str(body.get("text_body") or "").strip() or subject
    if not subject or not html_body:
        return JsonResponse({"error": "The email needs a subject and a body."}, status=400)
    if len(html_body.encode("utf-8")) > MAX_HTML_BODY_BYTES:
        return JsonResponse({"error": "The email body is too large."}, status=400)

    to_addresses, error = clean_email_list(body.get("to"), "To")
    if error:
        return JsonResponse({"error": error}, status=400)
    cc_addresses, error = clean_email_list(body.get("cc", []), "Cc")
    if error:
        return JsonResponse({"error": error}, status=400)
    if not to_addresses:
        return JsonResponse({"error": "Add at least one email address in To."}, status=400)
    if len(to_addresses) + len(cc_addresses) > MAX_RECIPIENTS:
        return JsonResponse({"error": f"Send to at most {MAX_RECIPIENTS} people at once."}, status=400)

    png_bytes, error = decode_ops_brief(body.get("ops_brief_png"))
    if error:
        return JsonResponse({"error": error}, status=400)
    attachments = [(safe_file_name(body.get("ops_brief_name")), png_bytes, "image/png")] if png_bytes else []

    summary_bytes, error = decode_ops_brief(body.get("summary_png"))
    if error:
        return JsonResponse({"error": error.replace("Ops Brief", "summary")}, status=400)
    if SUMMARY_IMAGE_PLACEHOLDER in html_body:
        if summary_bytes:
            remove_expired_summary_images()
            summary_url = request.build_absolute_uri(f"/reports/brief/{save_summary_image(summary_bytes)}.png")
            html_body = html_body.replace(SUMMARY_IMAGE_PLACEHOLDER, summary_url)
        else:
            html_body = re.sub(r'<p[^>]*><img[^>]*__CARGO_SUMMARY_IMAGE__[^>]*></p>', "", html_body)

    was_sent = send_notification_email(
        subject, text_body, to_addresses, html_body=html_body, cc_emails=cc_addresses,
        attachments=attachments, reply_to=request.user.email or None,
    )
    record_audit("send_report_email", "ReportEmail", "", None, {
        "subject": subject, "to": to_addresses, "cc": cc_addresses,
        "with_ops_brief": bool(png_bytes), "sent": was_sent,
    })
    if not was_sent:
        return JsonResponse({"error": "Brevo could not send the email. Check the server log and the Brevo sender address."}, status=502)
    recipient_count = len(to_addresses) + len(cc_addresses)
    return JsonResponse({"ok": True, "message": f"Sent to {recipient_count} recipient{'s' if recipient_count != 1 else ''}."})
