"""
User permissions: what each role, and each person, is allowed to do in CarGO.

Every permission has a built-in default per role (the way the portal worked before this page existed), so nothing
changes until the System Admin edits the matrix. A saved change for a person beats a saved change for their role,
and a saved change for a role beats the default.

System permissions (marked is_system) are always on for the System Admin (superuser) so nobody can lock the
System Admin out of the matrix. Operational permissions such as approving bookings follow the matrix only.
"""
from dataclasses import dataclass

from django.db import OperationalError, ProgrammingError


@dataclass(frozen=True)
class PermissionDefinition:
    code: str
    label: str
    group: str
    default_roles: tuple
    is_system: bool = False
    campus_scoped: bool = False


PERMISSIONS = (
    PermissionDefinition("approve_bookings", "Approve and reject bookings", "Approvals", ("PTR",), campus_scoped=True),
    PermissionDefinition("approve_accounts", "Approve and reject leader accounts", "Approvals", ("PTR",), campus_scoped=True),
    PermissionDefinition("release_vouchers", "Verify and release vouchers", "Payments", ("FI", "ACNT")),
    PermissionDefinition("view_fares", "See the fare matrix (view only)", "Data", ("FI", "ACNT", "MGMT", "ADMIN")),
    PermissionDefinition("edit_fares", "Update the fare matrix (own campus only unless all campuses)", "Data", ("ADMIN",), is_system=True, campus_scoped=True),
    PermissionDefinition("manage_data", "Add, edit and delete campuses, vehicles, services, events and other lists", "Data", ("ADMIN",), is_system=True),
    PermissionDefinition("manage_users", "Add and edit user accounts, and change permissions", "People", ("ADMIN",), is_system=True),
    PermissionDefinition("manage_issues", "Receive and resolve reported issues", "System", ("MGMT", "ADMIN"), is_system=True),
    PermissionDefinition("manage_backups", "Take and restore database backups", "System", ("ADMIN",), is_system=True),
    PermissionDefinition("view_audit", "Open the audit log and system health", "System", ("ADMIN",), is_system=True),
    PermissionDefinition("manage_alerts", "Set up Teams alerts and maintenance mode", "System", ("ADMIN",), is_system=True),
    PermissionDefinition("send_report_email", "Send the weekly report email to management through Brevo", "System", ("ADMIN",), is_system=True),
)
PERMISSION_BY_CODE = {definition.code: definition for definition in PERMISSIONS}

# Roles shown in the matrix, in order.
MATRIX_ROLES = ("PTR", "FI", "ACNT", "MGMT", "ADMIN", "LE")

TABLE_ERRORS = (OperationalError, ProgrammingError)


def default_allows(role_code, permission_code):
    definition = PERMISSION_BY_CODE[permission_code]
    return role_code in definition.default_roles


def has_permission(user, permission_code):
    """True when this person may do it: their own setting, else their role's setting, else the built-in default."""
    definition = PERMISSION_BY_CODE.get(permission_code)
    if definition is None or not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser and definition.is_system:
        return True
    from .models import RolePermission, UserPermission

    try:
        own_setting = UserPermission.objects.filter(user_id=user.pk, permission=permission_code).values_list("allowed", flat=True).first()
        if own_setting is not None:
            return own_setting
        role_setting = RolePermission.objects.filter(role=user.type, permission=permission_code).values_list("allowed", flat=True).first()
        if role_setting is not None:
            return role_setting
    except TABLE_ERRORS:
        pass  # tables not migrated yet: behave exactly as before
    return default_allows(user.type, permission_code)


def has_personal_grant(user, permission_code):
    """True when the System Admin allowed this permission for this one person (User permissions, 'This person' column)."""
    if permission_code not in PERMISSION_BY_CODE or not getattr(user, "is_authenticated", False):
        return False
    from .models import UserPermission

    try:
        return UserPermission.objects.filter(user_id=user.pk, permission=permission_code, allowed=True).exists()
    except TABLE_ERRORS:
        return False  # tables not migrated yet: behave exactly as before


def can_edit_fare_for_campus(user, campus):
    """Fares are edited only for the person's own campus, unless they work across all campuses."""
    if not has_permission(user, "edit_fares"):
        return False
    from .views import ALL_CAMPUS_TYPES

    if user.is_superuser or user.type in ALL_CAMPUS_TYPES:
        return True
    own_campus = getattr(user, "campus", None)
    return own_campus is not None and (own_campus.name == "Campus Main" or (campus is not None and campus.pk == own_campus.pk))


def permission_matrix():
    """Everything the matrix page needs: roles, permissions and the saved role changes."""
    from Account.models import UserType

    from .models import RolePermission

    role_names = dict(UserType.usertype_choices)
    saved = {(row.role, row.permission): row.allowed for row in RolePermission.objects.all()}
    cells = []
    for definition in PERMISSIONS:
        for role in MATRIX_ROLES:
            default_value = default_allows(role, definition.code)
            cells.append({
                "role": role, "permission": definition.code,
                "allowed": saved.get((role, definition.code), default_value),
                "default": default_value,
            })
    return {
        "roles": [{"code": role, "name": role_names.get(role, role)} for role in MATRIX_ROLES],
        "permissions": [{"code": definition.code, "label": definition.label, "group": definition.group, "is_system": definition.is_system} for definition in PERMISSIONS],
        "cells": cells,
    }
