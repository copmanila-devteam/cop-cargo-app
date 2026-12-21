"""
Manage data in Operations Intelligence (this replaces day-to-day work in Django admin).

GET    /reports/api/permissions/                   -> the role matrix, people with their own changes
POST   /reports/api/permissions/                   -> {role, permission, allowed}  or  {user_id, permission, allowed|null}
GET    /reports/api/manage/                        -> the lists this person may manage
GET    /reports/api/manage/<table>/                -> one list: columns, rows and the form fields
POST   /reports/api/manage/<table>/                -> add a row
PATCH  /reports/api/manage/<table>/<id>/           -> change a row (send only what changes)
GET    /reports/api/manage/<table>/<id>/delete-preview/ -> what deleting this row would also delete, and whether this person may
DELETE /reports/api/manage/<table>/<id>/           -> delete a row {password, confirmed_related}. The password is asked for every delete.
                                                      Only the System Admin may delete accounts, trips, or a row other records use.

Every call needs the password to have been confirmed in the last 15 minutes (reauth.py).
"""
import json
import re
from collections import Counter
from dataclasses import dataclass, field

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q, RestrictedError
from django.db.models.deletion import Collector
from django.forms import modelform_factory, model_to_dict
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from Account.models import UserType
from cashier.models import Campus, Cashier, City, Event, Matrix, ServiceSchedule, SubsidyType, Vehicle

from cashier.remarks_views import latest_account_decisions
from .audit import record_audit
from .models import EndpointCheck, RolePermission, UserPermission
from .permissions import MATRIX_ROLES, PERMISSION_BY_CODE, can_edit_fare_for_campus, has_permission, permission_matrix
from .reauth import require_recent_reauth, wrong_password_response
from .sign_in_analytics import local_time_text

MAX_PASSWORD_LENGTH = 128
MIN_PASSWORD_LENGTH = 8


@dataclass(frozen=True)
class ManagedTable:
    key: str
    label: str
    model: type
    fields: tuple
    permission: str = "manage_data"
    can_delete: bool = True
    extra: dict = field(default_factory=dict)
    # Only the System Admin (superuser) sees the list at all.
    system_admin_only: bool = False
    # False: rows can be looked at and deleted, never added or changed here (they are made by the portal itself).
    can_change: bool = True
    # 0 sends every row. A long list sends its newest rows and is searched on the server.
    row_limit: int = 0


TABLES = {table.key: table for table in (
    ManagedTable("users", "User accounts", UserType, ("email", "first_name", "last_name", "type", "campus", "go_group_id", "is_active", "is_active_leader"), "manage_users", can_delete=False),
    ManagedTable("fares", "Fare matrix", Matrix, ("city", "campus", "vehicle", "peso_price"), "edit_fares"),
    ManagedTable("campuses", "Campuses", Campus, ("name", "is_hidden")),
    ManagedTable("cities", "Cities", City, ("name", "is_hidden")),
    ManagedTable("vehicles", "Vehicles", Vehicle, ("name", "peso_price", "is_hidden")),
    ManagedTable("services", "Service schedule", ServiceSchedule, ("campus", "time", "days", "is_hidden")),
    ManagedTable("events", "Special events", Event, ("name", "description", "start_date", "end_date", "campus", "priority", "is_hidden")),
    ManagedTable("subsidies", "Subsidy types", SubsidyType, ("name", "is_hidden")),
    ManagedTable("endpoints", "Endpoint checks", EndpointCheck, ("name", "url", "is_enabled"), system_admin_only=True),  # 1.24.54
    ManagedTable("trips", "Trips and bookings", Cashier, ("date", "leader", "campus", "vehicle", "approved_by", "rejected"),
                 system_admin_only=True, can_change=False, row_limit=1000),
)}

# Plain names for what a delete also removes. A model that is not listed shows its own plural name.
RELATED_RECORD_NAMES = {
    "Cashier": "Trips and bookings", "Voucher": "Vouchers", "RemarksList": "Remarks", "CashierUsers": "Trip members", "CashierImage": "Trip photos",
    "CargoDetails": "Trip details", "UserType": "User accounts", "LeadersAttendees": "Go Group member links", "LeaderInvite": "Invite links",
    "InviteClaim": "Invite sign-ups", "Matrix": "Fares", "ServiceSchedule": "Service schedules", "UserPermission": "Personal permissions",
    "Notification": "Notifications", "NotificationPreference": "Notification settings",
}
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def read_json_body(request):
    try:
        body = json.loads(request.body or b"{}")
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def form_class_for(table):
    return modelform_factory(table.model, fields=list(table.fields))


def field_description(form_field, name):
    kind = "text"
    choices = []
    widget_name = type(form_field).__name__
    if hasattr(form_field, "choices"):
        kind = "select"
        choices = [{"value": str(value), "label": str(label)} for value, label in form_field.choices if value not in ("", None)]
    elif "Boolean" in widget_name:
        kind = "bool"
    elif widget_name in ("IntegerField",):
        kind = "number"
    elif widget_name == "DecimalField":
        kind = "decimal"
    elif widget_name == "TimeField":
        kind = "time"
    elif widget_name == "DateField":
        kind = "date"
    elif widget_name == "EmailField":
        kind = "email"
    elif "Textarea" in type(form_field.widget).__name__:
        kind = "textarea"
    return {"name": name, "label": str(form_field.label or name).replace("_", " ").capitalize(), "kind": kind, "required": form_field.required, "choices": choices}


def read_only_schema(table):
    """Columns of a list that is never edited here. No form is built, so a long choice list (every account) is not sent."""
    described = []
    for name in table.fields:
        model_field = table.model._meta.get_field(name)
        kind = "bool" if model_field.get_internal_type() == "BooleanField" else "text"
        described.append({"name": name, "label": str(model_field.verbose_name).replace("_", " ").capitalize(), "kind": kind, "required": False, "choices": []})
    return described


def schema_for(table):
    if not table.can_change:
        return read_only_schema(table)
    form = form_class_for(table)()
    described = [field_description(form.fields[name], name) for name in table.fields]
    if table.key == "users":
        described.append({"name": "password", "label": "Password (new accounts, or to reset one)", "kind": "password", "required": False, "choices": []})
    return described


def display_value(instance, name):
    value = getattr(instance, name)
    if value is None:
        return ""
    if name == "type":
        return instance.get_type_display()
    if name == "days":
        return instance.get_days_display()
    if name == "is_hidden":
        return "Hidden" if instance.is_hidden else "Shown"
    if hasattr(value, "strftime") and hasattr(value, "hour") and not hasattr(value, "year"):
        return value.strftime("%I:%M %p")
    return str(value)


def raw_value(instance, name):
    field_object = instance._meta.get_field(name)
    if field_object.is_relation:
        return getattr(instance, f"{name}_id")
    value = getattr(instance, name)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value) if value.__class__.__name__ == "Decimal" else value


def row_for(table, instance):
    return {
        "id": instance.pk,
        "values": {name: raw_value(instance, name) for name in table.fields},
        "text": {name: display_value(instance, name) for name in table.fields},
    }


def visible_rows(table, user):
    rows = table.model.objects.all()
    if table.key == "fares":
        rows = rows.select_related("city", "campus", "vehicle").order_by("campus__name", "city__name")
        if not can_edit_fare_for_campus(user, None):
            own = getattr(user, "campus", None)
            rows = rows.filter(campus=own) if own else rows.none()
    elif table.key == "users":
        rows = rows.select_related("campus").order_by("type", "first_name", "last_name", "email")
    elif table.key == "services":
        rows = rows.select_related("campus").order_by("campus__name", "days", "time")
    elif table.key == "events":
        rows = rows.order_by("-start_date", "-id")
    elif table.key == "trips":
        rows = rows.select_related("leader", "campus", "vehicle", "approved_by").order_by("-id")
    else:
        rows = rows.order_by("-id")
    return rows


def may_open_table(user, table):
    if table.system_admin_only and not user.is_superuser:
        return False
    return has_permission(user, table.permission)


def allowed_table(user, table_key):
    table = TABLES.get(table_key)
    if table is None or not may_open_table(user, table):
        return None
    return table


def searched_trips(rows, search_text):
    """Trips matching a trip number, a date (YYYY-MM-DD), or part of the leader's name, email or campus."""
    if search_text.isdigit():
        return rows.filter(pk=int(search_text))
    if ISO_DATE.match(search_text):
        return rows.filter(date=search_text)
    return rows.filter(Q(leader__first_name__icontains=search_text) | Q(leader__last_name__icontains=search_text)
                       | Q(leader__email__icontains=search_text) | Q(campus__name__icontains=search_text))


def gated(view):
    """Login, password re-confirmation, then the view."""
    return login_required(login_url="login-cargo")(require_recent_reauth(view))


# ---------- permissions matrix ----------

def account_details(person, decision=None):
    """What the side panel in User permissions shows about an account: the Manage data fields plus the sign-in facts."""
    return {
        "first_name": person.first_name or "", "last_name": person.last_name or "", "role_name": person.get_type_display(),
        "is_active": person.is_active, "is_active_leader": person.is_active_leader, "is_system_admin": person.is_superuser,
        "go_group_id": person.go_group_id, "date_joined": local_time_text(person.date_joined)[:10],
        "date_approved": person.date_approved.isoformat() if person.date_approved else "",
        "last_sign_in": local_time_text(person.last_login),
        # 1.24.43: the latest approve or reject of a leader account, with its remark and the role of who decided
        "decision": decision,
    }


@gated
@require_http_methods(["GET", "POST"])
def permissions_api(request):
    if not has_permission(request.user, "manage_users"):
        return JsonResponse({"error": "You are not allowed to change permissions."}, status=403)
    if request.method == "POST":
        return save_permission(request)
    people = []
    own_changes = {}
    for change in UserPermission.objects.all():
        own_changes.setdefault(change.user_id, {})[change.permission] = change.allowed
    all_people = list(UserType.objects.select_related("campus").order_by("type", "first_name", "last_name", "email"))
    account_decisions = latest_account_decisions([person.pk for person in all_people if person.type == "LE"])
    for person in all_people:
        people.append({
            "id": person.pk, "name": f"{person.first_name or ''} {person.last_name or ''}".strip() or person.email,
            "email": person.email, "role": person.type, "campus": person.campus.name if person.campus else "",
            "changes": own_changes.get(person.pk, {}),
            "details": account_details(person, account_decisions.get(person.pk)),
            "effective": {code: has_permission(person, code) for code in PERMISSION_BY_CODE},
        })
    return JsonResponse({**permission_matrix(), "people": people})


def save_permission(request):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the change as JSON."}, status=400)
    permission_code = body.get("permission")
    if permission_code not in PERMISSION_BY_CODE:
        return JsonResponse({"error": "That permission does not exist."}, status=400)
    allowed = body.get("allowed")
    if allowed is not None and not isinstance(allowed, bool):
        return JsonResponse({"error": "Send allowed as true, false or null."}, status=400)
    if "user_id" in body:
        person = UserType.objects.filter(pk=body["user_id"]).first()
        if person is None:
            return JsonResponse({"error": "That person does not exist."}, status=400)
        if person.pk == request.user.pk and permission_code == "manage_users" and allowed is False:
            return JsonResponse({"error": "You cannot remove your own access to this page."}, status=400)
        before = has_permission(person, permission_code)
        if allowed is None:
            UserPermission.objects.filter(user=person, permission=permission_code).delete()
        else:
            UserPermission.objects.update_or_create(user=person, permission=permission_code, defaults={"allowed": allowed, "updated_by": request.user})
        record_audit("update_permission", "UserPermission", str(person.pk), {permission_code: before}, {permission_code: has_permission(person, permission_code)}, actor=request.user)
        return JsonResponse({"ok": True})
    role = body.get("role")
    if role not in MATRIX_ROLES or allowed is None:
        return JsonResponse({"error": "Choose a role and allowed or not allowed."}, status=400)
    if role == request.user.type and permission_code == "manage_users" and allowed is False and not request.user.is_superuser:
        return JsonResponse({"error": "You cannot remove your own role's access to this page."}, status=400)
    previous = RolePermission.objects.filter(role=role, permission=permission_code).values_list("allowed", flat=True).first()
    RolePermission.objects.update_or_create(role=role, permission=permission_code, defaults={"allowed": allowed, "updated_by": request.user})
    record_audit("update_permission", "RolePermission", role, {permission_code: previous}, {permission_code: allowed}, actor=request.user)
    return JsonResponse({"ok": True})


# ---------- managed lists ----------

@gated
@require_GET
def manage_index_api(request):
    tables = [{"key": table.key, "label": table.label} for table in TABLES.values() if may_open_table(request.user, table)]
    return JsonResponse({"tables": tables})


def fare_campus_error(user, form_or_instance_campus):
    if not can_edit_fare_for_campus(user, form_or_instance_campus):
        return JsonResponse({"error": "You can only change fares of your own campus."}, status=403)
    return None


@gated
@require_http_methods(["GET", "POST"])
def manage_table_api(request, table_key):
    table = allowed_table(request.user, table_key)
    if table is None:
        return JsonResponse({"error": "You are not allowed to manage this list."}, status=403)
    if request.method == "POST":
        if not table.can_change:
            return JsonResponse({"error": "Rows cannot be added to this list here."}, status=400)
        return create_row(request, table)
    matching_rows = visible_rows(table, request.user)
    search_text = str(request.GET.get("search") or "").strip()[:100]
    if table.key == "trips" and search_text:
        matching_rows = searched_trips(matching_rows, search_text)
    total_rows = matching_rows.count()
    rows = [row_for(table, instance) for instance in (matching_rows[:table.row_limit] if table.row_limit else matching_rows)]
    return JsonResponse({
        "key": table.key, "label": table.label, "fields": schema_for(table), "rows": rows,
        "can_delete": table.can_delete or request.user.is_superuser, "can_change": table.can_change,
        "row_limit": table.row_limit, "total_rows": total_rows,
        **({"unused_origins": unused_origins_summary()} if table.key == "cities" else {}),
    })


# ---------- 1.24.53: origins never used in a trip ----------

def unused_origins():
    """Cities that no trip ever started from. A city with fares but no trips still counts as never used."""
    return City.objects.filter(city_entries__isnull=True)


def unused_origins_summary():
    never_used = unused_origins()
    count, hidden_count = never_used.count(), never_used.filter(is_hidden=True).count()
    return {"count": count, "hidden": hidden_count, "all_hidden": count > 0 and hidden_count == count}


@gated
@require_http_methods(["POST"])
def hide_unused_origins_api(request):
    """Tick: hide every never-used origin from the dropdowns. Untick: show them again. Origins used in a trip are never touched."""
    if allowed_table(request.user, "cities") is None:
        return JsonResponse({"error": "You are not allowed to manage this list."}, status=403)
    body = read_json_body(request)
    if body is None or not isinstance(body.get("hidden"), bool):
        return JsonResponse({"error": "Send hidden as true or false."}, status=400)
    should_hide = body["hidden"]
    changed_count = unused_origins().exclude(is_hidden=should_hide).update(is_hidden=should_hide)
    if changed_count:
        record_audit("update_data", "City", "", {"never_used_origins_hidden": not should_hide}, {"never_used_origins_hidden": should_hide, "origins_changed": changed_count}, actor=request.user)
    return JsonResponse({"ok": True, "changed": changed_count, "unused_origins": unused_origins_summary()})


def clean_password(password):
    if len(password) < MIN_PASSWORD_LENGTH or len(password) > MAX_PASSWORD_LENGTH:
        return f"The password must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters."
    return ""


def create_row(request, table):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the row as JSON."}, status=400)
    form = form_class_for(table)(data=body)
    password = str(body.get("password") or "")
    if table.key == "users":
        problem = clean_password(password)
        if problem:
            return JsonResponse({"error": problem}, status=400)
    if not form.is_valid():
        return JsonResponse({"error": first_form_error(form), "fields": form.errors.get_json_data()}, status=400)
    if table.key == "fares":
        denied = fare_campus_error(request.user, form.cleaned_data.get("campus"))
        if denied:
            return denied
    try:
        with transaction.atomic():
            instance = form.save(commit=False)
            if table.key == "users":
                instance.set_password(password)
            instance.save()
    except IntegrityError:
        return JsonResponse({"error": "That already exists."}, status=400)
    record_audit("create_data", table.model.__name__, str(instance.pk), None, {"label": str(instance)[:120]}, actor=request.user)
    return JsonResponse({"row": row_for(table, instance)}, status=201)


def first_form_error(form):
    for field_name, errors in form.errors.items():
        label = form.fields[field_name].label if field_name in form.fields else field_name
        return f"{label}: {errors[0]}"
    return "Check the form."


def related_records(instance):
    """
    What the database deletes together with this row, as [{"name": "Vouchers", "count": 3}], largest first.
    Raises ProtectedError or RestrictedError when another record forbids the delete.
    """
    collector = Collector(using="default")
    collector.collect([instance])
    counts = Counter()
    for model, objects in collector.data.items():
        counts[model] += len(objects)
    for queryset in collector.fast_deletes:
        counts[queryset.model] += queryset.count()
    counts[type(instance)] -= 1  # the row itself
    named = [{"name": RELATED_RECORD_NAMES.get(model.__name__, str(model._meta.verbose_name_plural).capitalize()), "count": count}
             for model, count in counts.items() if count > 0]
    return sorted(named, key=lambda record: (-record["count"], record["name"]))


def delete_refusal(user, table, instance, related_total):
    """Why this person may not delete this row, or "" when they may."""
    if table.model is UserType:
        if not user.is_superuser:
            return "Accounts are not deleted. Untick Active to switch one off."
        if instance.pk == user.pk:
            return "You cannot delete your own account."
        if instance.is_superuser and not UserType.objects.filter(is_superuser=True, is_active=True).exclude(pk=instance.pk).exists():
            return "This is the last System Admin account, so it cannot be deleted."
    if related_total > 0 and not user.is_superuser:
        return f"This is used by {related_total} other record{'s' if related_total != 1 else ''}, so it cannot be deleted."
    return ""


def delete_plan(user, table, instance):
    """Everything the delete window needs: the row's name, what goes with it, and whether this person may delete it."""
    label = str(instance)[:120]
    try:
        related = related_records(instance)
    except (ProtectedError, RestrictedError):
        return {"label": label, "related": [], "related_total": 0, "can_delete": False, "reason": "This is used by other records that must be kept, so it cannot be deleted."}
    related_total = sum(record["count"] for record in related)
    reason = delete_refusal(user, table, instance, related_total)
    return {"label": label, "related": related, "related_total": related_total, "can_delete": not reason, "reason": reason,
            "confirm_text": text_to_type_before_delete(table, instance)}


def text_to_type_before_delete(table, instance):
    """1.24.45: an account is deleted only after its email is typed, so the wrong row is never deleted by a slip. "" for other lists."""
    return (instance.email or "") if table.model is UserType else ""


def find_row(request, table_key, row_id):
    """(table, row, error answer) for one row of a list this person may manage."""
    table = allowed_table(request.user, table_key)
    if table is None:
        return None, None, JsonResponse({"error": "You are not allowed to manage this list."}, status=403)
    instance = visible_rows(table, request.user).filter(pk=row_id).first()
    if instance is None:
        return table, None, JsonResponse({"error": "That row does not exist."}, status=404)
    if table.key == "fares":
        denied = fare_campus_error(request.user, instance.campus)
        if denied:
            return table, instance, denied
    return table, instance, None


@gated
@require_GET
def delete_preview_api(request, table_key, row_id):
    table, instance, error_answer = find_row(request, table_key, row_id)
    if error_answer:
        return error_answer
    return JsonResponse(delete_plan(request.user, table, instance))


@gated
@require_http_methods(["PATCH", "DELETE"])
def manage_row_api(request, table_key, row_id):
    table, instance, error_answer = find_row(request, table_key, row_id)
    if error_answer:
        return error_answer
    if request.method == "DELETE":
        return delete_row(request, table, instance)
    if not table.can_change:
        return JsonResponse({"error": "Rows of this list cannot be changed here."}, status=400)
    return update_row(request, table, instance)


def update_row(request, table, instance):
    body = read_json_body(request)
    if body is None:
        return JsonResponse({"error": "Send the change as JSON."}, status=400)
    old_values = {name: display_value(instance, name) for name in table.fields}
    form = form_class_for(table)(data={**model_to_dict(instance, fields=list(table.fields)), **body}, instance=instance)
    if not form.is_valid():
        return JsonResponse({"error": first_form_error(form), "fields": form.errors.get_json_data()}, status=400)
    if table.key == "fares":
        denied = fare_campus_error(request.user, form.cleaned_data.get("campus"))
        if denied:
            return denied
    if table.key == "users" and instance.pk == request.user.pk and (not form.cleaned_data.get("is_active") or form.cleaned_data.get("type") != instance.type):
        return JsonResponse({"error": "You cannot deactivate yourself or change your own role here."}, status=400)
    password = str(body.get("password") or "")
    if table.key == "users" and password:
        problem = clean_password(password)
        if problem:
            return JsonResponse({"error": problem}, status=400)
    try:
        with transaction.atomic():
            saved = form.save(commit=False)
            if table.key == "users" and password:
                saved.set_password(password)
            saved.save()
    except IntegrityError:
        return JsonResponse({"error": "That already exists."}, status=400)
    new_values = {name: display_value(saved, name) for name in table.fields}
    if table.key != "fares" and old_values != new_values:  # fare changes are logged by the fare audit already
        record_audit("update_data", table.model.__name__, str(saved.pk), old_values, new_values, actor=request.user)
    return JsonResponse({"row": row_for(table, saved)})


def delete_row(request, table, instance):
    """
    Order of checks: may this person delete it at all, is the password right, did they see the current list of
    records that go with it. Only then is anything deleted, in one transaction.
    """
    plan = delete_plan(request.user, table, instance)
    if not plan["can_delete"]:
        return JsonResponse({"error": plan["reason"]}, status=400)
    body = read_json_body(request) or {}
    refusal = wrong_password_response(request, str(body.get("password") or ""))
    if refusal:
        return refusal
    if plan["confirm_text"] and str(body.get("confirm_text") or "").strip().lower() != plan["confirm_text"].lower():
        return JsonResponse({"error": f"Type {plan['confirm_text']} exactly to delete this account."}, status=400)
    if plan["related_total"] > 0 and body.get("confirmed_related") != plan["related_total"]:
        return JsonResponse({"error": "The records that would be deleted with this one have changed. Review them and confirm again.", **plan}, status=409)
    object_id = str(instance.pk)
    try:
        with transaction.atomic():
            instance.delete()
    except (ProtectedError, RestrictedError):
        return JsonResponse({"error": "This is used by other records that must be kept, so it cannot be deleted."}, status=400)
    deleted_with_it = {record["name"]: record["count"] for record in plan["related"]}
    record_audit("delete_data", table.model.__name__, object_id, {"label": plan["label"], "deleted_with_it": deleted_with_it}, None, actor=request.user)
    return JsonResponse({"ok": True, "deleted_related": plan["related_total"]})
