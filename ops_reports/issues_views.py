"""
Issues: leader problems and escalations that Operations Admin and System Admin work through.

GET  /reports/api/issues/           -> every issue, plus who can be assigned and which campuses exist
POST /reports/api/issues/           -> log a new issue {subject, campus, message}
GET  /reports/api/issues/<id>/      -> one issue with its message thread
POST /reports/api/issues/<id>/      -> change it {status, assigned_to, message}; send only what changes
GET  /reports/api/issues/report/    -> the issues the signed-in person reported themselves (any role, newest first)
POST /reports/api/issues/report/    -> report a technical issue to the System Admin {category, subject, message, page}
"""
import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from Account.models import UserType
from cashier.models import Campus

from .models import Issue, IssueMessage
from .permissions import has_permission

ISSUE_MANAGER_TYPES = {"MGMT", "ADMIN"}  # people who can be assigned an issue; System Admin (superuser) is always included
REPORT_CATEGORIES = ["Cannot sign in", "A page shows an error", "Wrong or missing data", "Approvals or vouchers", "Something is slow", "Other"]
MAX_MESSAGE_LENGTH = 4000
MAX_SUBJECT_LENGTH = Issue._meta.get_field("subject").max_length
STATUS_CODES = [code for code, _label in Issue.STATUSES]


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


def create_reported_issue(request):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the report as JSON."}, status=400)
    category = str(body.get("category") or "Other").strip()
    if category not in REPORT_CATEGORIES:
        category = "Other"
    subject = str(body.get("subject") or "").strip()
    message = str(body.get("message") or "").strip()
    if not subject:
        return JsonResponse({"error": "Write a short title for the problem."}, status=400)
    if not message:
        return JsonResponse({"error": "Describe what happened so the System Admin can look into it."}, status=400)
    if len(message) > MAX_MESSAGE_LENGTH:
        return JsonResponse({"error": f"The description can be at most {MAX_MESSAGE_LENGTH} characters."}, status=400)
    full_subject = f"[{category}] {subject}"[:MAX_SUBJECT_LENGTH]
    page = str(body.get("page") or "").strip()[:200]
    details = message + (f"\n\nPage: {page}" if page else "") + f"\nReported by: {request.user.email}"
    issue = Issue.objects.create(subject=full_subject, campus=getattr(request.user, "campus", None), raised_by=request.user)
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
