"""
Audit log and sign-in tracking.

Every write here happens AFTER the main save and inside try/except plus a savepoint, so a failure in logging
(for example the ops_reports tables not being migrated yet) can never stop an approval, payment or sign-in.

What is recorded:
  approve, reject, update_amount, update_subsidy, update_remarks   changes to a cashier record
  update_fare, create_fare                                         changes to the fare matrix (also MatrixHistory)
  update_role                                                      account type, active or administrator flags
  login success / failure                                          LoginAttempt rows for the System health page
"""
import logging
from decimal import Decimal

from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.db import models, transaction
from django.db.models.signals import post_save, pre_save

from .request_context import client_ip_address, current_request

logger = logging.getLogger(__name__)

CASHIER_TRACKED_FIELDS = ("approved_by_id", "rejected", "subsidy_amount", "amount_released", "remarks")
ACCOUNT_TRACKED_FIELDS = ("type", "is_active", "is_superuser")
MAX_EMAIL_LENGTH = 254


def _json_safe(instance, field_name):
    """
    The field's value as it is compared and stored. Money fields become a fixed-decimal string, so a float 0.0 or an int 150
    held in memory equals the Decimal("150.00") read back from the database.
    """
    value = getattr(instance, field_name)
    field = instance._meta.get_field(field_name)
    if isinstance(field, models.DecimalField) and value is not None:
        return str(Decimal(str(value)).quantize(Decimal(1).scaleb(-field.decimal_places)))
    return value


def _acting_user():
    request = current_request()
    user = getattr(request, "user", None)
    return user if user is not None and user.is_authenticated else None


def record_audit(action, model, object_id="", old_value=None, new_value=None, actor=None):
    """Write one audit entry. Never raises."""
    from .models import AuditLog

    try:
        actor = actor or _acting_user()
        with transaction.atomic():
            AuditLog.objects.create(
                actor=actor, actor_email=getattr(actor, "email", "") or "",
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


def _record_sign_in(email, succeeded, request):
    from .models import LoginAttempt

    try:
        with transaction.atomic():
            LoginAttempt.objects.create(email=(email or "")[:MAX_EMAIL_LENGTH], ip=client_ip_address(request or current_request()), success=succeeded)
    except Exception:
        logger.warning("Could not record the sign-in attempt", exc_info=True)


def record_successful_sign_in(sender, request, user, **kwargs):
    _record_sign_in(getattr(user, "email", ""), True, request)


def record_failed_sign_in(sender, credentials, request=None, **kwargs):
    _record_sign_in(credentials.get("username") or credentials.get("email") or "", False, request)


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
    user_logged_in.connect(record_successful_sign_in, dispatch_uid="ops-signin-success")
    user_login_failed.connect(record_failed_sign_in, dispatch_uid="ops-signin-failure")
