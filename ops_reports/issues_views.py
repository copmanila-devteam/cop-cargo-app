"""
Issues: leader problems and escalations that Operations Admin and System Admin work through.

GET  /reports/api/issues/           -> every issue, plus who can be assigned and which campuses exist
POST /reports/api/issues/           -> log a new issue {subject, campus, message}
GET  /reports/api/issues/<id>/      -> one issue with its message thread
POST /reports/api/issues/<id>/      -> change it {status, assigned_to, message}; send only what changes
GET  /reports/api/issues/report/    -> the issues the signed-in person reported themselves (any role, newest first)
POST /reports/api/issues/report/    -> report a technical issue to the System Admin {category, subject, message, page, screenshot}
GET  /reports/api/issues/<id>/screenshot/ -> the picture sent with a report (issue managers and the person who sent it)
GET  /reports/api/issues/report-anonymous/ -> the report categories, for the sign-in page (no sign-in needed)
POST /reports/api/issues/report-anonymous/ -> a report from someone who cannot sign in {category, subject, message, page, screenshot, email | cop_id | first_name + last_name}
"""
import base64
import binascii
import json
from datetime import timedelta
from io import BytesIO

from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.http import FileResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods
from PIL import Image, UnidentifiedImageError

from Account.models import UserType
from cashier.models import Campus

from .audit import client_ip_address
from .models import Issue, IssueMessage, LoginAttempt
from .permissions import has_permission

ISSUE_MANAGER_TYPES = {"MGMT", "ADMIN"}  # people who can be assigned an issue; System Admin (superuser) is always included
REPORT_CATEGORIES = ["Cannot sign in", "A page shows an error", "Wrong or missing data", "Approvals or vouchers", "Something is slow", "Other"]
MAX_MESSAGE_LENGTH = 4000
MAX_SUBJECT_LENGTH = Issue._meta.get_field("subject").max_length
STATUS_CODES = [code for code, _label in Issue.STATUSES]
MAX_PAGE_URL_LENGTH = Issue._meta.get_field("page_url").max_length
MAX_BROWSER_LENGTH = Issue._meta.get_field("browser").max_length
# The browser shrinks the screenshot before sending it; anything larger than this is refused. Django's own request limit is 2.5 MB.
MAX_SCREENSHOT_BYTES = 1_500_000
SCREENSHOT_FILE_TYPES = {"JPEG": ("jpg", "image/jpeg"), "PNG": ("png", "image/png")}
# Reports sent without signing in: at most this many per hour from one address, so the form cannot be used to flood the Issues page.
ANONYMOUS_REPORTS_PER_HOUR = 5
ANONYMOUS_REPORT_WINDOW_SECONDS = 60 * 60
MAX_CONTACT_LENGTH = 150
SIGN_IN_HISTORY_HOURS = 24
ANONYMOUS_CONTACT_NEEDED = "Tell us who you are: your email, your COP ID or Go Group ID, or your first and last name."


def can_manage_issues(user) -> bool:
    return has_permission(user, "manage_issues")


def person_name(user) -> str:
    if user is None:
        return ""
    return f"{user.first_name or ''} {user.last_name or ''}".strip() or user.email


def campus_label(campus) -> str:
    return campus.name.removeprefix("Campus ").strip() if campus else ""


def local_time_text(moment) -> str:
    return timezone.localtime(moment).strftime("%Y-%m-%d %H:%M") if moment else ""


def issue_to_dict(issue) -> dict:
    return {
        "id": issue.id,
        "subject": issue.subject,
        "campus": campus_label(issue.campus),
        "raised_by": person_name(issue.raised_by),
        "status": issue.status,
        "assigned_to": issue.assigned_to_id,
        "assigned_to_name": person_name(issue.assigned_to),
        "created_at": local_time_text(issue.created_at),
        "resolved_at": local_time_text(issue.resolved_at),
        "message_count": issue.messages.count(),
        "page_url": issue.page_url,
        "browser": issue.browser,
        "has_screenshot": bool(issue.screenshot),
    }


def message_to_dict(message) -> dict:
    return {"id": message.id, "author": person_name(message.author), "body": message.body, "created_at": local_time_text(message.created_at)}


def people_who_can_be_assigned():
    managers = UserType.objects.filter(is_active=True).filter(type__in=ISSUE_MANAGER_TYPES) | UserType.objects.filter(is_active=True, is_superuser=True)
    return [{"id": person.id, "name": person_name(person)} for person in managers.distinct().order_by("first_name", "last_name", "email")]


def read_json_body(request):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def find_campus(campus_text):
    campus_text = (campus_text or "").strip()
    if not campus_text:
        return None
    return Campus.objects.filter(name__in=[campus_text, f"Campus {campus_text}"]).first()


def create_issue(request):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the issue as JSON."}, status=400)
    subject = str(body.get("subject") or "").strip()
    if not subject:
        return JsonResponse({"error": "Describe the issue in the subject."}, status=400)
    if len(subject) > MAX_SUBJECT_LENGTH:
        return JsonResponse({"error": f"The subject can be at most {MAX_SUBJECT_LENGTH} characters."}, status=400)
    campus_text = str(body.get("campus") or "").strip()
    campus = find_campus(campus_text)
    if campus_text and campus is None:
        return JsonResponse({"error": "That campus does not exist."}, status=400)
    issue = Issue.objects.create(subject=subject, campus=campus, raised_by=request.user)
    first_message = str(body.get("message") or "").strip()
    if first_message:
        IssueMessage.objects.create(issue=issue, author=request.user, body=first_message)
    return JsonResponse({"issue": issue_to_dict(issue)}, status=201)


@login_required(login_url="login-cargo")
@require_http_methods(["GET", "POST"])
def issues_api(request):
    if not can_manage_issues(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    if request.method == "POST":
        return create_issue(request)
    issues = Issue.objects.select_related("campus", "raised_by", "assigned_to").prefetch_related("messages")
    return JsonResponse({
        "issues": [issue_to_dict(issue) for issue in issues],
        "assignees": people_who_can_be_assigned(),
        "campuses": [campus_label(campus) for campus in Campus.objects.order_by("name")],
        "statuses": [{"code": code, "label": label} for code, label in Issue.STATUSES],
    })


def update_issue(request, issue):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the change as JSON."}, status=400)
    if "status" in body:
        if body["status"] not in STATUS_CODES:
            return JsonResponse({"error": "That status does not exist."}, status=400)
        issue.status = body["status"]
        issue.resolved_at = timezone.now() if issue.status == "resolved" else None
    if "assigned_to" in body:
        new_assignee_id = body["assigned_to"]
        if new_assignee_id in (None, ""):
            issue.assigned_to = None
        else:
            allowed_ids = {person["id"] for person in people_who_can_be_assigned()}
            if new_assignee_id not in allowed_ids:
                return JsonResponse({"error": "That person cannot be assigned issues."}, status=400)
            issue.assigned_to = UserType.objects.get(pk=new_assignee_id)
    issue.save()
    new_message = str(body.get("message") or "").strip()
    if new_message:
        IssueMessage.objects.create(issue=issue, author=request.user, body=new_message)
    return None


@login_required(login_url="login-cargo")
@require_http_methods(["GET", "POST"])
def issue_detail_api(request, pk):
    if not can_manage_issues(request.user):
        return JsonResponse({"error": "Not allowed"}, status=403)
    issue = Issue.objects.select_related("campus", "raised_by", "assigned_to").filter(pk=pk).first()
    if issue is None:
        return JsonResponse({"error": "That issue does not exist."}, status=404)
    if request.method == "POST":
        error_response = update_issue(request, issue)
        if error_response is not None:
            return error_response
    messages = [message_to_dict(message) for message in issue.messages.select_related("author")]
    return JsonResponse({"issue": issue_to_dict(issue), "messages": messages})


def report_to_dict(issue) -> dict:
    return {"id": issue.id, "subject": issue.subject, "status": issue.status, "created_at": local_time_text(issue.created_at), "resolved_at": local_time_text(issue.resolved_at)}


def read_screenshot(data_url):
    """
    The picture the browser sent as a data URL. Returns (file, extension, error text).
    No picture is fine: (None, "", ""). The bytes must really be a JPEG or PNG, whatever the data URL claims.
    """
    if not data_url:
        return None, "", ""
    if not isinstance(data_url, str) or not data_url.startswith("data:image/") or ";base64," not in data_url:
        return None, "", "The screenshot could not be read. Send the report without it."
    try:
        picture_bytes = base64.b64decode(data_url.split(";base64,", 1)[1], validate=True)
    except (binascii.Error, ValueError):
        return None, "", "The screenshot could not be read. Send the report without it."
    if len(picture_bytes) > MAX_SCREENSHOT_BYTES:
        return None, "", "The screenshot is too large. Send the report without it."
    try:
        with Image.open(BytesIO(picture_bytes)) as picture:
            picture_format = picture.format
            picture.verify()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        return None, "", "The screenshot could not be read. Send the report without it."
    if picture_format not in SCREENSHOT_FILE_TYPES:
        return None, "", "The screenshot must be a JPEG or PNG picture."
    return ContentFile(picture_bytes), SCREENSHOT_FILE_TYPES[picture_format][0], ""


def sign_in_summary(user) -> str:
    """Who sent the report and when they last signed in, so the System Admin can tell an account problem from a page problem."""
    role = user.get_type_display() if hasattr(user, "get_type_display") else user.type
    last_sign_in = local_time_text(user.last_login) or "not recorded"
    summary = f"Signed in: yes, as {role}. Last sign-in: {last_sign_in}"
    # 1.24.21: how and on what they signed in, from the sign-in record
    latest_record = LoginAttempt.objects.filter(user=user, success=True).order_by("-at").first()
    if latest_record:
        from .sign_in_analytics import describe_browser, method_name

        described = describe_browser(latest_record.browser)
        summary += f"\nSign-in method: {method_name(latest_record.method)}. Signed in on: {described['device'] or 'device not recorded'}, {described['label']}"
    return summary


def read_report(request):
    """
    The parts every report has, signed in or not: (report, error answer).
    report = {body, category, subject, message, page, browser, screenshot_file, screenshot_extension}.
    """
    body = read_json_body(request)
    if body is None:
        return None, JsonResponse({"error": "Send the report as JSON."}, status=400)
    category = str(body.get("category") or "Other").strip()
    if category not in REPORT_CATEGORIES:
        category = "Other"
    subject = str(body.get("subject") or "").strip()
    message = str(body.get("message") or "").strip()
    if not subject:
        return None, JsonResponse({"error": "Write a short title for the problem."}, status=400)
    # 1.24.48: the description is optional. The title, the page and the picture are enough to start looking,
    # and not everyone can put the problem into more words.
    if len(message) > MAX_MESSAGE_LENGTH:
        return None, JsonResponse({"error": f"The description can be at most {MAX_MESSAGE_LENGTH} characters."}, status=400)
    screenshot_file, screenshot_extension, screenshot_error = read_screenshot(body.get("screenshot"))
    if screenshot_error:
        return None, JsonResponse({"error": screenshot_error}, status=400)
    return {
        "body": body, "category": category, "subject": subject, "message": message,
        "page": str(body.get("page") or "").strip()[:MAX_PAGE_URL_LENGTH],
        "browser": str(request.META.get("HTTP_USER_AGENT") or "").strip()[:MAX_BROWSER_LENGTH],
        "screenshot_file": screenshot_file, "screenshot_extension": screenshot_extension,
    }, None


def create_reported_issue(request):
    report, error_answer = read_report(request)
    if error_answer:
        return error_answer
    category, subject, message, page, browser = report["category"], report["subject"], report["message"], report["page"], report["browser"]
    screenshot_file, screenshot_extension = report["screenshot_file"], report["screenshot_extension"]
    full_subject = f"[{category}] {subject}"[:MAX_SUBJECT_LENGTH]
    campus = getattr(request.user, "campus", None)
    details = "\n".join(line for line in [
        message, "",
        f"Page: {page}" if page else "",
        f"Reported by: {request.user.email}",
        f"Campus: {campus_label(campus) or 'not set'}",
        f"Browser: {browser or 'not sent'}",
        sign_in_summary(request.user),
        "Screenshot: attached" if screenshot_file else "Screenshot: none",
    ] if line is not None)
    issue = Issue.objects.create(subject=full_subject, campus=campus, raised_by=request.user, page_url=page, browser=browser)
    if screenshot_file:
        issue.screenshot.save(f"issue-{issue.id}.{screenshot_extension}", screenshot_file)
    IssueMessage.objects.create(issue=issue, author=request.user, body=details)
    return JsonResponse({"issue": report_to_dict(issue)}, status=201)


@login_required(login_url="login-cargo")
@require_http_methods(["GET", "POST"])
def report_issue_api(request):
    """Open to every signed-in role, because anyone can run into a technical problem."""
    if request.method == "POST":
        return create_reported_issue(request)
    own_issues = Issue.objects.filter(raised_by=request.user).order_by("-created_at")[:20]
    return JsonResponse({"issues": [report_to_dict(issue) for issue in own_issues], "categories": REPORT_CATEGORIES})


@login_required(login_url="login-cargo")
@require_GET
def issue_screenshot(request, pk):
    """The picture sent with a report. Only issue managers and the person who sent it may see it."""
    issue = Issue.objects.filter(pk=pk).first()
    if issue is None or not issue.screenshot:
        return JsonResponse({"error": "This issue has no screenshot."}, status=404)
    if not (can_manage_issues(request.user) or issue.raised_by_id == request.user.id):
        return JsonResponse({"error": "Not allowed"}, status=403)
    content_type = "image/png" if issue.screenshot.name.lower().endswith(".png") else "image/jpeg"
    response = FileResponse(issue.screenshot.open("rb"), content_type=content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, no-store"
    return response


# ---------- report from the sign-in page, without signing in ----------


def read_contact(body):
    """Who the person says they are: (contact, error text). One way is enough: email, COP ID / Go Group ID, or first and last name."""
    contact = {name: str(body.get(name) or "").strip()[:MAX_CONTACT_LENGTH] for name in ("email", "cop_id", "first_name", "last_name")}
    if not (contact["email"] or contact["cop_id"] or (contact["first_name"] and contact["last_name"])):
        return contact, ANONYMOUS_CONTACT_NEEDED
    return contact, ""


def accounts_matching(contact):
    """Accounts that fit what the person typed, best clue first. Nothing here is ever told to the person who sent the report."""
    if contact["email"]:
        return UserType.objects.filter(email__iexact=contact["email"])
    if contact["cop_id"].isdigit():
        return UserType.objects.filter(go_group_id=int(contact["cop_id"]))
    if contact["first_name"] and contact["last_name"]:
        return UserType.objects.filter(first_name__iexact=contact["first_name"], last_name__iexact=contact["last_name"])
    return UserType.objects.none()


def account_summary(accounts):
    """One line for the System Admin: whether an account fits, and its state."""
    found = list(accounts.select_related("campus")[:3])
    if not found:
        return "Account match: none"
    if len(found) > 1:
        return f"Account match: more than one account ({', '.join(account.email for account in found)})"
    account = found[0]
    state = "active" if account.is_active else "switched off"
    if account.type == "LE":
        state += ", leader approved" if account.is_active_leader else ", leader not approved yet"
    return f"Account match: {account.email} ({account.get_type_display()}, {campus_label(account.campus) or 'no campus'}, {state}). Last sign-in: {local_time_text(account.last_login) or 'never'}"


def sign_in_monitoring(email, ip_address):
    """Recent sign-in tries for the email the person typed and from their address, so an account problem shows at once."""
    since = timezone.now() - timedelta(hours=SIGN_IN_HISTORY_HOURS)
    lines = []
    if email:
        for_email = LoginAttempt.objects.filter(email__iexact=email, at__gte=since)
        lines.append(f"Sign-ins with this email in the last {SIGN_IN_HISTORY_HOURS} hours: {for_email.filter(success=False).count()} failed, {for_email.filter(success=True).count()} successful")
    if ip_address:
        lines.append(f"Failed sign-ins from this address in the last {SIGN_IN_HISTORY_HOURS} hours: {LoginAttempt.objects.filter(ip=ip_address, at__gte=since, success=False).count()}")
    return lines


def is_over_the_anonymous_limit(ip_address):
    """Counts this report and says whether the address has sent too many this hour."""
    counter_key = f"ops-anonymous-report:{ip_address or 'unknown'}"
    reports_so_far = cache.get(counter_key, 0)
    if reports_so_far >= ANONYMOUS_REPORTS_PER_HOUR:
        return True
    cache.set(counter_key, reports_so_far + 1, ANONYMOUS_REPORT_WINDOW_SECONDS)
    return False


def create_anonymous_issue(request):
    report, error_answer = read_report(request)
    if error_answer:
        return error_answer
    body = report["body"]
    # A field people never see. A filled one means a script sent the form: answer as if it worked and keep nothing.
    if str(body.get("website") or "").strip():
        return JsonResponse({"ok": True}, status=201)
    contact, contact_error = read_contact(body)
    if contact_error:
        return JsonResponse({"error": contact_error}, status=400)
    ip_address = client_ip_address(request)
    if is_over_the_anonymous_limit(ip_address):
        return JsonResponse({"error": "Too many reports were sent from this connection. Try again in an hour, or ask your leader to contact I.T."}, status=429)
    accounts = accounts_matching(contact)
    only_account = accounts.first() if accounts.count() == 1 else None
    campus = only_account.campus if only_account else None
    said_who = ", ".join(part for part in [
        f"email {contact['email']}" if contact["email"] else "",
        f"COP ID or Go Group ID {contact['cop_id']}" if contact["cop_id"] else "",
        f"name {contact['first_name']} {contact['last_name']}".rstrip() if contact["first_name"] or contact["last_name"] else "",
    ] if part)
    details = "\n".join([
        report["message"], "",
        f"Page: {report['page']}" if report["page"] else "Page: not sent",
        "Reported by: someone who was not signed in",
        f"Says they are: {said_who}",
        account_summary(accounts),
        f"Campus: {campus_label(campus) or 'not known'}",
        f"Browser: {report['browser'] or 'not sent'}",
        f"Address: {ip_address or 'not known'}",
        "Signed in: no",
        *sign_in_monitoring(contact["email"], ip_address),
        "Screenshot: attached" if report["screenshot_file"] else "Screenshot: none",
    ])
    issue = Issue.objects.create(subject=f"[Sign-in page] [{report['category']}] {report['subject']}"[:MAX_SUBJECT_LENGTH], campus=campus, raised_by=None,
                                 page_url=report["page"], browser=report["browser"])
    if report["screenshot_file"]:
        issue.screenshot.save(f"issue-{issue.id}.{report['screenshot_extension']}", report["screenshot_file"])
    IssueMessage.objects.create(issue=issue, author=None, body=details)
    # The same answer whether or not an account fits, so the form cannot be used to find out who has an account.
    return JsonResponse({"ok": True}, status=201)


@require_http_methods(["GET", "POST"])
def report_issue_anonymous_api(request):
    """For the sign-in page: a person who cannot sign in can still reach the System Admin. Protected by the CSRF check, a per-address limit and a hidden trap field."""
    if request.method == "POST":
        return create_anonymous_issue(request)
    return JsonResponse({"categories": REPORT_CATEGORIES})
