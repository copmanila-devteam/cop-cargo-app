import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import Cashier, RemarksList

# UserType.type codes allowed to leave a remark: Pastor, Finance (cashier), Accountant
REMARK_ROLES = ('PTR', 'FI', 'ACNT')


# Excel export columns, one per remark owner. The first is the remark CarGO writes itself (for example "LATE - 12 mins").
REMARK_EXPORT_HEADERS = ['System Remarks', 'Pastor Remarks', 'Cashier Remarks', 'Accounting Remarks']


def latest_role_remarks_for(cashiers):
    """Latest remark per role for many Cashier entries in one query: {cashier_id: {'PTR': {...}, 'FI': {...}, 'ACNT': {...}}}."""
    remarks_by_cashier = {}
    entries = (RemarksList.objects
               .filter(cashier_id__in=[cashier.pk for cashier in cashiers], user__isnull=False, user__type__in=REMARK_ROLES)
               .select_related('user')
               .order_by('timestamp'))
    for remark in entries:  # ascending, so the latest remark of each role wins
        remarks_by_cashier.setdefault(remark.cashier_id, {})[remark.user.type] = serialize_remark(remark)
    return remarks_by_cashier


def remark_export_cells(cashier, remarks_by_cashier):
    """The four remark cells of one export row, in REMARK_EXPORT_HEADERS order. A role remark ends with who wrote it."""
    role_remarks = remarks_by_cashier.get(cashier.pk, {})
    cells = [cashier.remarks or '']
    for role in REMARK_ROLES:
        remark = role_remarks.get(role)
        cells.append(f"{remark['description']} ({remark['user_name']})" if remark else '')
    return cells


DECISION_REMARK_MAX_LENGTH = RemarksList._meta.get_field('description').max_length
REJECTION_NEEDS_A_REASON = 'Write the reason before rejecting.'


def read_decision_remark(request, is_required):
    """
    The Remarks typed in the Approve or Reject confirmation. Returns (remark, error text).
    Approving may leave it empty; rejecting must give a reason. A request with no body counts as an empty remark.
    """
    body = {}
    # Only a JSON body carries remarks. A plain form post (an older page, or a test) has none.
    if request.body and (request.content_type or '').startswith('application/json'):
        try:
            body = json.loads(request.body)
        except (json.JSONDecodeError, UnicodeDecodeError):
            return '', 'The remarks could not be read. Try again.'
    remark = str((body.get('remarks') if isinstance(body, dict) else '') or '').strip()
    if is_required and not remark:
        return '', REJECTION_NEEDS_A_REASON
    if len(remark) > DECISION_REMARK_MAX_LENGTH:
        return '', f'Remarks can be at most {DECISION_REMARK_MAX_LENGTH} characters.'
    return remark, ''


def save_decision_remark(cashier, user, remark):
    """Keeps the remark as this person's remark on the trip, where the Remarks window and the exports already read it."""
    if remark:
        RemarksList.objects.update_or_create(cashier=cashier, user=user, defaults={'description': remark, 'timestamp': timezone.now()})


def record_account_decision(leader_account, decided_by, was_approved, remark):
    """A leader account has no remarks of its own, so the decision and its remark go to the audit log."""
    from ops_reports.audit import record_audit

    record_audit('leader_account_approved' if was_approved else 'leader_account_rejected', 'UserType', leader_account.pk,
                 new_value={'leader': leader_account.email, 'remarks': remark}, actor=decided_by)


def serialize_remark(remark):
    user = remark.user
    return {
        'description': remark.description,
        'timestamp': timezone.localtime(remark.timestamp).isoformat(),
        'user_name': f'{user.first_name or ""} {user.last_name or ""}'.strip() or user.email,
    }


def get_role_remarks(cashier):
    # """Latest remark per role for a Cashier entry: {'PTR': {...} | None, 'FI': ..., 'ACNT': ...}."""
    result = {role: None for role in REMARK_ROLES}
    entries = (RemarksList.objects
               .filter(cashier=cashier, user__isnull=False)
               .select_related('user')
               .order_by('timestamp'))
    for remark in entries:  # ascending, so the latest remark of each role wins
        if remark.user.type in result:
            result[remark.user.type] = serialize_remark(remark)
    return result


@login_required
@require_GET
def get_remarks(request, pk):
    """System remarks plus the latest remark per role for Cashier entry `pk`."""
    if request.user.type not in REMARK_ROLES:
        return JsonResponse({'status': 'error', 'message': 'You are not allowed to view remarks'}, status=403)

    cashier = get_object_or_404(Cashier, pk=pk)
    return JsonResponse({
        'status': 'success',
        'data': {
            'remarks': cashier.remarks,
            'role_remarks': get_role_remarks(cashier),
        },
    })


@login_required
@require_POST
def submit_remark(request, pk):
    """Save the logged-in user's remark for Cashier entry `pk`."""
    if request.user.type not in REMARK_ROLES:
        return JsonResponse({'status': 'error', 'message': 'You are not allowed to add remarks'}, status=403)

    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'status': 'error', 'message': 'Invalid JSON'}, status=400)

    description = (data.get('remarks') or '').strip()
    if not description:
        return JsonResponse({'status': 'error', 'message': 'Remark cannot be empty'}, status=400)
    if len(description) > 300:
        return JsonResponse({'status': 'error', 'message': 'Remark must be 300 characters or fewer'}, status=400)

    cashier = get_object_or_404(Cashier, pk=pk)

    # One remark per user per entry. Resubmitting edits it; the timestamp is
    # refreshed manually because the field is auto_now_add.
    remark, _ = RemarksList.objects.update_or_create(
        cashier=cashier, user=request.user,
        defaults={'description': description, 'timestamp': timezone.now()},
    )

    return JsonResponse({
        'status': 'success',
        'message': 'Remark saved',
        'role': request.user.type,
        'remark': serialize_remark(remark),
    })
