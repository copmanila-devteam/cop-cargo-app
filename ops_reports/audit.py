"""
Audit log and sign-in tracking.

Every write here happens AFTER the main save and inside try/except plus a savepoint, so a failure in logging
(for example the ops_reports tables not being migrated yet) can never stop an approval, payment or sign-in.

What is recorded:
  approve, reject, update_amount, update_subsidy, update_remarks   changes to a cashier record
  update_fare, create_fare                                         changes to the fare matrix (also MatrixHistory)
  update_role                                                      account type, active or administrator flags
  update_teams_alerts, update_maintenance                          Teams webhook settings and maintenance mode (the webhook address itself is never stored)
  create_issue, update_issue, delete_issue, create_backup          Issues raised, changed and deleted, and database backups taken
  password_reset_request, password_reset_complete                  password reset requests and completed resets
  sign_in, sign_in_failed                                          every role's successful and failed sign-ins (also LoginAttempt rows for System health)
  create_booking, create_voucher                                   a Leader's new trip, and the voucher made when it is approved (the voucher code is never stored)
  add_member, remove_member                                        a member added to or removed from a Leader's saved members
  invite_sign_up, approve_invite_sign_up, decline_invite_sign_up   a sign-up through an invite link, and the Leader's decision
  send_email                                                       every notification email (who it went to and its subject, never its text)
  export_download                                                  every file downloaded from the portal and every export made in Operations Intelligence
  update_remark                                                    1.24.50: a remark on a trip that was reworded, with the wording before and after
  add_trip_member, add_trip_photo, add_remark                      1.24.42: each member put on a trip, each photo uploaded for a trip, each remark written on a trip
  create_account, sign_out                                         1.24.42: a new account (sign-up or made by an administrator), and every sign-out
  The password reset email is a send_email entry since 1.24.42 (the reset link is never stored).
"""
import logging
from decimal import Decimal

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.db import models, transaction
from django.db.models.signals import post_delete, post_save, pre_save

from .request_context import client_ip_address, current_request

logger = logging.getLogger(__name__)

CASHIER_TRACKED_FIELDS = ("approved_by_id", "rejected", "subsidy_amount", "amount_released", "remarks")
ACCOUNT_TRACKED_FIELDS = ("type", "is_active", "is_superuser")
TEAMS_ALERT_TRACKED_FIELDS = ("is_enabled", "minimum_level", "send_times")
MAINTENANCE_TRACKED_FIELDS = ("is_enabled", "message", "expected_back")
ISSUE_TRACKED_FIELDS = ("status", "assigned_to_id", "resolved_at")
MAX_EMAIL_LENGTH = 254
MAX_BROWSER_LENGTH = 400
MAX_RECIPIENTS_LOGGED = 10
MAX_SUBJECT_LOGGED = 150


def _json_safe(instance, field_name):
    """
    The field's value as it is compared and stored. Money fields become a fixed-decimal string, so a float 0.0 or an int 150
    held in memory equals the Decimal("150.00") read back from the database.
    """
    value = getattr(instance, field_name)
    field = instance._meta.get_field(field_name)
    if isinstance(field, models.DecimalField) and value is not None:
        return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-field.decimal_places)))
    if hasattr(value, "isoformat"):  # dates and times (for example an issue's resolved_at) cannot be stored as JSON as they are
        return value.isoformat()
    return value


def _acting_user():
    request = current_request()
    user = getattr(request, "user", None)
    return user if user is not None and user.is_authenticated else None


def record_audit(action, model, object_id="", old_value=None, new_value=None, actor=None, actor_email=""):
    """Write one audit entry. Never raises."""
    from .models import AuditLog

    try:
        actor = actor or _acting_user()
        with transaction.atomic():
            AuditLog.objects.create(
                actor=actor, actor_email=getattr(actor, "email", "") or actor_email or "",
                action=action, model=model, object_id=str(object_id),
                old_value=old_value, new_value=new_value,
            )
    except Exception:  # logging must never break the real work
        logger.warning("Could not write the audit entry %s for %s %s", action, model, object_id, exc_info=True)


def _snapshot(instance, field_names):
    return {name: _json_safe(instance, name) for name in field_names}


def _remember_old_values(sender, instance, field_names, update_fields):
    """pre_save: keep the stored values on the instance so post_save can compare. Never raises."""
    instance._audit_old_values = None
    if instance.pk is None or (update_fields is not None and not set(field_names) & set(update_fields)):
        return
    try:
        stored = sender.objects.filter(pk=instance.pk).first()
        if stored is not None:
            instance._audit_old_values = _snapshot(stored, field_names)
    except Exception:
        logger.warning("Could not read the old values of %s %s", sender.__name__, instance.pk, exc_info=True)


def _changed_values(instance, field_names):
    old_values = getattr(instance, "_audit_old_values", None)
    if old_values is None:
        return {}, {}
    new_values = _snapshot(instance, field_names)
    changed = [name for name in field_names if old_values[name] != new_values[name]]
    return {name: old_values[name] for name in changed}, {name: new_values[name] for name in changed}


def _cashier_actions(old_changes, new_changes):
    actions = []
    if new_changes.get("rejected") is True:
        actions.append("reject")
    if "approved_by_id" in new_changes and new_changes["approved_by_id"] is not None:
        actions.append("approve")
    if "amount_released" in new_changes:
        actions.append("update_amount")
    if "subsidy_amount" in new_changes:
        actions.append("update_subsidy")
    if "remarks" in new_changes:
        actions.append("update_remarks")
    return actions


def remember_cashier_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, CASHIER_TRACKED_FIELDS, update_fields)


def never_break_the_save(handler):
    """
    For the handlers that only add an audit entry. Whatever goes wrong while the entry is put together (a row deleted in the
    same step, a signal sent without a record) is logged and swallowed, so the booking, sign-up or approval still goes through.
    """
    def guarded(sender, instance=None, **kwargs):
        try:
            return handler(sender, instance=instance, **kwargs)
        except Exception:
            logger.warning("Could not write the audit entry in %s", handler.__name__, exc_info=True)
            return None
    guarded.__name__ = handler.__name__
    return guarded


def _person_label(user):
    return getattr(user, "email", "") or str(user or "")


@never_break_the_save
def log_booking_created(sender, instance, created=False, **kwargs):
    if created:
        record_audit("create_booking", "Cashier", instance.pk, None, {
            "leader": _person_label(instance.leader), "campus": str(instance.campus or ""), "date": str(instance.date or ""),
            # 1.24.42: where from, in what, and for which service
            "origin": str(instance.start_location or ""), "vehicle": str(instance.vehicle or ""), "service": str(instance.service_schedule or instance.event or ""),
        })


MAX_REMARK_LOGGED = 150


@never_break_the_save
def log_trip_member_added(sender, instance, created=False, **kwargs):
    """One entry for each member put on a trip, so the log shows who rode, not only that a trip was booked."""
    if created:
        record_audit("add_trip_member", "CargoDetails", instance.pk, None, {"trip": instance.cashier_id, "member": str(instance.cargo.attendee)})


@never_break_the_save
def log_trip_photo_added(sender, instance, created=False, **kwargs):
    if created:
        record_audit("add_trip_photo", "CashierImage", instance.pk, None, {"trip": instance.cashier_id})


REMARK_TRACKED_FIELDS = ("description",)


def remember_remark_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, REMARK_TRACKED_FIELDS, update_fields)


@never_break_the_save
def log_remark_added(sender, instance, created=False, **kwargs):
    if created:
        record_audit("add_remark", "RemarksList", instance.pk, None, {"trip": instance.cashier_id, "remark": (instance.description or "")[:MAX_REMARK_LOGGED]},
                     actor=_acting_user() or instance.user)
        return
    # 1.24.50: a remark is one row per person per trip, so writing again rewords it. Keep both wordings.
    old_changes, new_changes = _changed_values(instance, REMARK_TRACKED_FIELDS)
    if new_changes:
        record_audit("update_remark", "RemarksList", instance.pk, {"remark": (old_changes["description"] or "")[:MAX_REMARK_LOGGED]},
                     {"trip": instance.cashier_id, "remark": (new_changes["description"] or "")[:MAX_REMARK_LOGGED]}, actor=_acting_user() or instance.user)


@never_break_the_save
def log_account_created(sender, instance, created=False, **kwargs):
    """A sign-up has nobody signed in, so the entry carries the new account's own email."""
    if created:
        new_email = (getattr(instance, "email", "") or "")[:MAX_EMAIL_LENGTH]
        record_audit("create_account", "UserType", instance.pk, None, {"email": new_email, "type": instance.type, "campus": str(instance.campus or "")}, actor_email=new_email)


@never_break_the_save
def record_sign_out(sender, request, user, **kwargs):
    if user is not None:
        record_audit("sign_out", "UserType", user.pk, None, {"ip": client_ip_address(request or current_request())}, actor=user)


def log_cashier_after_save(sender, instance, created, **kwargs):
    if created:
        return
    old_changes, new_changes = _changed_values(instance, CASHIER_TRACKED_FIELDS)
    for action in _cashier_actions(old_changes, new_changes):
        record_audit(action, "Cashier", instance.pk, old_changes, new_changes)


def remember_fare_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, ("peso_price",), update_fields)


def log_fare_after_save(sender, instance, created, **kwargs):
    from .models import MatrixHistory

    if created:
        record_audit("create_fare", "Matrix", instance.pk, None, {"peso_price": _json_safe(instance, "peso_price")})
        return
    old_changes, new_changes = _changed_values(instance, ("peso_price",))
    if not new_changes:
        return
    record_audit("update_fare", "Matrix", instance.pk, old_changes, new_changes)
    try:
        with transaction.atomic():
            MatrixHistory.objects.create(matrix=instance, old_price=old_changes["peso_price"], new_price=new_changes["peso_price"], changed_by=_acting_user())
    except Exception:
        logger.warning("Could not write the fare history for Matrix %s", instance.pk, exc_info=True)


def remember_account_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, ACCOUNT_TRACKED_FIELDS, update_fields)


def log_account_after_save(sender, instance, created, **kwargs):
    if created:
        return
    old_changes, new_changes = _changed_values(instance, ACCOUNT_TRACKED_FIELDS)
    if new_changes:
        record_audit("update_role", "UserType", instance.pk, old_changes, new_changes)


def _record_sign_in(email, succeeded, request, user=None, method="password"):
    """One row per sign-in try, with the browser as it named itself. The Sign-ins page reads these (sign_in_analytics.py)."""
    from .models import LoginAttempt
    from .sign_in_analytics import delete_old_sign_ins_once_a_day

    request = request or current_request()
    browser = str(getattr(request, "META", {}).get("HTTP_USER_AGENT") or "")[:MAX_BROWSER_LENGTH]
    try:
        with transaction.atomic():
            LoginAttempt.objects.create(email=(email or "")[:MAX_EMAIL_LENGTH], ip=client_ip_address(request), success=succeeded,
                                        user=user if succeeded else None, browser=browser, method=method)
        delete_old_sign_ins_once_a_day()
    except Exception:
        logger.warning("Could not record the sign-in attempt", exc_info=True)


def remember_teams_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, TEAMS_ALERT_TRACKED_FIELDS + ("webhook_url",), update_fields)


def log_teams_after_save(sender, instance, created, **kwargs):
    if created:
        return
    old_changes, new_changes = _changed_values(instance, TEAMS_ALERT_TRACKED_FIELDS + ("webhook_url",))
    if not new_changes:
        return
    # The webhook address works like a password, so only record that it changed
    if "webhook_url" in new_changes:
        new_changes["webhook_url"] = "changed"
        old_changes["webhook_url"] = "previous address (hidden)"
    record_audit("update_teams_alerts", "TeamsAlertSetting", instance.pk, old_changes, new_changes)


def remember_maintenance_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, MAINTENANCE_TRACKED_FIELDS, update_fields)


def log_maintenance_after_save(sender, instance, created, **kwargs):
    if created:
        return
    old_changes, new_changes = _changed_values(instance, MAINTENANCE_TRACKED_FIELDS)
    if new_changes:
        record_audit("update_maintenance", "MaintenanceSetting", instance.pk, old_changes, new_changes)


def remember_issue_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, ISSUE_TRACKED_FIELDS, update_fields)


def log_issue_after_save(sender, instance, created, **kwargs):
    if created:
        record_audit("create_issue", "Issue", instance.pk, None, {"subject": instance.subject, "status": instance.status})
        return
    old_changes, new_changes = _changed_values(instance, ISSUE_TRACKED_FIELDS)
    if new_changes:
        record_audit("update_issue", "Issue", instance.pk, old_changes, new_changes)


def log_issue_after_delete(sender, instance, **kwargs):
    record_audit("delete_issue", "Issue", instance.pk, {"subject": instance.subject, "status": instance.status}, None)


def log_backup_after_save(sender, instance, created, **kwargs):
    # The automatic hourly backups would add 24 entries a day nobody acted on; people's own backups are logged
    if created and not instance.file.startswith("db.hourly."):
        record_audit("create_backup", "Backup", instance.pk, None, {"file": instance.file, "status": instance.status})


def record_password_reset_request(email):
    """Called when someone asks for a reset link. The address is stored as typed, because the person may not have an account."""
    record_audit("password_reset_request", "User", "", None, {"email": (email or "")[:MAX_EMAIL_LENGTH]}, actor_email=(email or "")[:MAX_EMAIL_LENGTH])


def record_password_reset_complete(user):
    record_audit("password_reset_complete", "User", user.pk, None, {"email": getattr(user, "email", "") or ""}, actor=user)


def record_successful_sign_in(sender, request, user, **kwargs):
    _record_sign_in(getattr(user, "email", ""), True, request, user=user)
    # Every role (Pastor included) gets an Audit Log entry as well as the System health row
    record_audit("sign_in", "UserType", user.pk, None, {"ip": client_ip_address(request or current_request())}, actor=user)


def record_failed_sign_in(sender, credentials, request=None, **kwargs):
    email = credentials.get("username") or credentials.get("email") or ""
    _record_sign_in(email, False, request)
    record_audit("sign_in_failed", "Login", "", None, {"email": email[:MAX_EMAIL_LENGTH], "ip": client_ip_address(request or current_request())}, actor_email=email[:MAX_EMAIL_LENGTH])


# ---------- 1.24.24: bookings, vouchers, members and invite sign-ups ----------

INVITE_CLAIM_TRACKED_FIELDS = ("status",)
INVITE_DECISION_ACTIONS = {"selected": "approve_invite_sign_up", "declined": "decline_invite_sign_up"}


@never_break_the_save
def log_voucher_after_save(sender, instance, created=False, **kwargs):
    # The voucher code works like cash at the Cashier desk, so the log only says which trip got one.
    if created:
        record_audit("create_voucher", "Voucher", instance.pk, None, {"trip": instance.cashier_id})


def _member_link_values(link):
    return {"member": str(link.attendee), "leader": _person_label(link.leader)}


@never_break_the_save
def log_member_link_after_save(sender, instance, created=False, **kwargs):
    if created:
        record_audit("add_member", "LeadersAttendees", instance.pk, None, _member_link_values(instance))


@never_break_the_save
def log_member_link_after_delete(sender, instance, **kwargs):
    try:
        values = _member_link_values(instance)
    except Exception:  # the member or the leader was deleted in the same step
        values = {"member": str(getattr(instance, "attendee_id", "")), "leader": str(getattr(instance, "leader_id", ""))}
    record_audit("remove_member", "LeadersAttendees", instance.pk, values, None)


def remember_invite_claim_before_save(sender, instance, update_fields=None, **kwargs):
    _remember_old_values(sender, instance, INVITE_CLAIM_TRACKED_FIELDS, update_fields)


@never_break_the_save
def log_invite_claim_after_save(sender, instance, created=False, **kwargs):
    person = {"name": f"{instance.first_name} {instance.last_name}".strip(), "leader": _person_label(instance.invite.leader)}
    if created:
        # Nobody is signed in on the invite page, so the entry carries the email the person typed.
        record_audit("invite_sign_up", "InviteClaim", instance.pk, None, person, actor_email=(instance.email or "")[:MAX_EMAIL_LENGTH])
        return
    old_changes, new_changes = _changed_values(instance, INVITE_CLAIM_TRACKED_FIELDS)
    decision = INVITE_DECISION_ACTIONS.get(new_changes.get("status"))
    if decision:
        record_audit(decision, "InviteClaim", instance.pk, old_changes, {**new_changes, **person})


def record_email_sent(subject, recipient_emails, was_sent):
    """One entry per notification email: who and what about, never the text (it can hold names and amounts)."""
    recipients = [str(email)[:MAX_EMAIL_LENGTH] for email in list(recipient_emails or [])[:MAX_RECIPIENTS_LOGGED]]
    record_audit("send_email", "Email", "", None, {"to": recipients, "recipients": len(list(recipient_emails or [])), "subject": str(subject or "")[:MAX_SUBJECT_LOGGED], "sent": bool(was_sent)})


def record_export(user, file_name, page, row_count=None):
    values = {"file": str(file_name or "")[:MAX_SUBJECT_LOGGED], "page": str(page or "")[:MAX_SUBJECT_LOGGED]}
    if row_count is not None:
        values["rows"] = row_count
    record_audit("export_download", "Export", "", None, values, actor=user)


def connect_audit_signals():
    """Called once from OpsReportsConfig.ready()."""
    from Account.models import UserType
    from cashier.models import Cashier, Matrix

    pairs = (
        (Cashier, remember_cashier_before_save, log_cashier_after_save),
        (Matrix, remember_fare_before_save, log_fare_after_save),
        (UserType, remember_account_before_save, log_account_after_save),
    )
    for model, before_save, after_save in pairs:
        pre_save.connect(before_save, sender=model, dispatch_uid=f"ops-audit-pre-{model.__name__}")
        post_save.connect(after_save, sender=model, dispatch_uid=f"ops-audit-post-{model.__name__}")
    from .models import Backup, Issue, MaintenanceSetting, TeamsAlertSetting

    more_pairs = (
        (TeamsAlertSetting, remember_teams_before_save, log_teams_after_save),
        (MaintenanceSetting, remember_maintenance_before_save, log_maintenance_after_save),
        (Issue, remember_issue_before_save, log_issue_after_save),
    )
    for model, before_save, after_save in more_pairs:
        pre_save.connect(before_save, sender=model, dispatch_uid=f"ops-audit-pre-{model.__name__}")
        post_save.connect(after_save, sender=model, dispatch_uid=f"ops-audit-post-{model.__name__}")
    post_delete.connect(log_issue_after_delete, sender=Issue, dispatch_uid="ops-audit-delete-Issue")
    post_save.connect(log_backup_after_save, sender=Backup, dispatch_uid="ops-audit-post-Backup")
    from cashier.models import InviteClaim, LeadersAttendees, Voucher

    post_save.connect(log_booking_created, sender=Cashier, dispatch_uid="ops-audit-created-Cashier")
    post_save.connect(log_voucher_after_save, sender=Voucher, dispatch_uid="ops-audit-post-Voucher")
    post_save.connect(log_member_link_after_save, sender=LeadersAttendees, dispatch_uid="ops-audit-post-LeadersAttendees")
    post_delete.connect(log_member_link_after_delete, sender=LeadersAttendees, dispatch_uid="ops-audit-delete-LeadersAttendees")
    pre_save.connect(remember_invite_claim_before_save, sender=InviteClaim, dispatch_uid="ops-audit-pre-InviteClaim")
    post_save.connect(log_invite_claim_after_save, sender=InviteClaim, dispatch_uid="ops-audit-post-InviteClaim")
    from cashier.models import CargoDetails, CashierImage, RemarksList

    post_save.connect(log_trip_member_added, sender=CargoDetails, dispatch_uid="ops-audit-post-CargoDetails")
    post_save.connect(log_trip_photo_added, sender=CashierImage, dispatch_uid="ops-audit-post-CashierImage")
    pre_save.connect(remember_remark_before_save, sender=RemarksList, dispatch_uid="ops-audit-pre-RemarksList")
    post_save.connect(log_remark_added, sender=RemarksList, dispatch_uid="ops-audit-post-RemarksList")
    post_save.connect(log_account_created, sender=UserType, dispatch_uid="ops-audit-created-UserType")
    user_logged_out.connect(record_sign_out, dispatch_uid="ops-signout")
    user_logged_in.connect(record_successful_sign_in, dispatch_uid="ops-signin-success")
    user_login_failed.connect(record_failed_sign_in, dispatch_uid="ops-signin-failure")
