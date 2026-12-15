"""
Manage data in Operations Intelligence (this replaces day-to-day work in Django admin).

GET    /reports/api/permissions/                   -> the role matrix, people with their own changes
POST   /reports/api/permissions/                   -> {role, permission, allowed}  or  {user_id, permission, allowed|null}
GET    /reports/api/manage/                        -> the lists this person may manage
GET    /reports/api/manage/<table>/                -> one list: columns, rows and the form fields
POST   /reports/api/manage/<table>/                -> add a row
PATCH  /reports/api/manage/<table>/<id>/           -> change a row (send only what changes)
DELETE /reports/api/manage/<table>/<id>/           -> delete a row that nothing else uses

Every call needs the password to have been confirmed in the last 15 minutes (reauth.py).
"""
import json
from dataclasses import dataclass, field

from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.db.models.deletion import Collector
from django.forms import modelform_factory, model_to_dict
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_http_methods

from Account.models import UserType
from cashier.models import Campus, City, Event, Matrix, ServiceSchedule, SubsidyType, Vehicle

from .audit import record_audit
from .models import RolePermission, UserPermission
from .permissions import MATRIX_ROLES, PERMISSION_BY_CODE, can_edit_fare_for_campus, has_permission, permission_matrix
from .reauth import require_recent_reauth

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


TABLES = {table.key: table for table in (
    ManagedTable("users", "User accounts", UserType, ("email", "first_name", "last_name", "type", "campus", "go_group_id", "is_active", "is_active_leader"), "manage_users", can_delete=False),
    ManagedTable("fares", "Fare matrix", Matrix, ("city", "campus", "vehicle", "peso_price"), "edit_fares"),
    ManagedTable("campuses", "Campuses", Campus, ("name",)),
    ManagedTable("cities", "Cities", City, ("name",)),
    ManagedTable("vehicles", "Vehicles", Vehicle, ("name", "peso_price")),
    ManagedTable("services", "Service schedule", ServiceSchedule, ("campus", "time", "days")),
    ManagedTable("events", "Special events", Event, ("name", "description", "start_date", "end_date", "campus", "priority")),
    ManagedTable("subsidies", "Subsidy types", SubsidyType, ("name",)),
)}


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


def schema_for(table):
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
    else:
        rows = rows.order_by("-id")
    return rows


def allowed_table(user, table_key):
    table = TABLES.get(table_key)
    if table is None or not has_permission(user, table.permission):
        return None
    return table


def gated(view):
    """Login, password re-confirmation, then the view."""
    return login_required(login_url="login-cargo")(require_recent_reauth(view))


# ---------- permissions matrix ----------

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
    for person in UserType.objects.select_related("campus").order_by("type", "first_name", "last_name", "email"):
        people.append({
            "id": person.pk, "name": f"{person.first_name or ''} {person.last_name or ''}".strip() or person.email,
            "email": person.email, "role": person.type, "campus": person.campus.name if person.campus else "",
            "changes": own_changes.get(person.pk, {}),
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
    tables = [{"key": table.key, "label": table.label} for table in TABLES.values() if has_permission(request.user, table.permission)]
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
        return create_row(request, table)
    rows = [row_for(table, instance) for instance in visible_rows(table, request.user)]
    return JsonResponse({"key": table.key, "label": table.label, "fields": schema_for(table), "rows": rows, "can_delete": table.can_delete})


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


def blocking_use_count(instance):
    """How many other records would be deleted along with this one. Deleting is refused when it is not zero."""
    collector = Collector(using="default")
    collector.collect([instance])
    return sum(len(objects) for objects in collector.data.values()) + sum(queryset.count() for queryset in collector.fast_deletes) - 1


@gated
@require_http_methods(["PATCH", "DELETE"])
def manage_row_api(request, table_key, row_id):
    table = allowed_table(request.user, table_key)
    if table is None:
        return JsonResponse({"error": "You are not allowed to manage this list."}, status=403)
    instance = visible_rows(table, request.user).filter(pk=row_id).first()
    if instance is None:
        return JsonResponse({"error": "That row does not exist."}, status=404)
    if table.key == "fares":
        denied = fare_campus_error(request.user, instance.campus)
        if denied:
            return denied
    if request.method == "DELETE":
        return delete_row(request, table, instance)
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
    if not table.can_delete:
        return JsonResponse({"error": "Accounts are not deleted. Untick Active to switch one off."}, status=400)
    try:
        in_use = blocking_use_count(instance)
        if in_use > 0:
            return JsonResponse({"error": f"This is used by {in_use} other record{'s' if in_use != 1 else ''}, so it cannot be deleted."}, status=400)
        label = str(instance)[:120]
        object_id = str(instance.pk)
        instance.delete()
    except ProtectedError:
        return JsonResponse({"error": "This is used by other records, so it cannot be deleted."}, status=400)
    record_audit("delete_data", table.model.__name__, object_id, {"label": label}, None, actor=request.user)
    return JsonResponse({"ok": True})
