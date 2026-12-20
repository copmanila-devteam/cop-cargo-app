"""What a signed-in person sees when they open a page their role may not use."""
from django.shortcuts import redirect, render

from Account.auth import Usertype

PORTAL_ROOT_PATH = '/'


def may_open_role_page(user, home_roles, shared_permission=None):
    """
    A classic page belongs to its home role (for example the Cashier desk to 'FI'). It also opens for one
    person of another role when the System Admin gave that person the permission the page is for.
    """
    if user.type in home_roles:
        return True
    if shared_permission is None:
        return False
    from ops_reports.permissions import has_personal_grant
    return has_personal_grant(user, shared_permission)


def home_url_for(user):
    """The first page of this person's own role."""
    if getattr(user, 'is_superuser', False):
        return '/reports/'
    return Usertype.get(getattr(user, 'type', ''), '/login/')


def access_denied_page(request, exception=None):
    """The 403 page, with a button back to the person's own home page."""
    context = {'home_url': home_url_for(request.user) if request.user.is_authenticated else '/login/'}
    return render(request, 'error_pages/403_page.html', context, status=403)


def wrong_role_response(request):
    """
    A signed-in person opened a page of another role. The portal address itself (/) still sends them
    to their own home page, so a bookmark of the site keeps working. Any other page says "no access".
    """
    if request.path == PORTAL_ROOT_PATH:
        return redirect(home_url_for(request.user))
    return access_denied_page(request)


# ---------- Pastor and Cashier views for one person ----------

# The original pages of each role, and the permission that lets a person of the other role open them
# (the System Admin ticks it under User permissions, "This person").
ROLE_VIEWS = (
    {"key": "pastor", "label": "Pastor view", "url": "/approvals_list/", "home_roles": ("PTR",), "permission": "approve_bookings",
     "paths": ("/approvals_list/", "/leaders/approvals_list/", "/approval-history/")},
    {"key": "cashier", "label": "Cashier view", "url": "/?classic=1", "home_roles": ("FI",), "permission": "release_vouchers", "paths": ("/",)},
)


def role_views_for(user):
    """The Pastor and Cashier views this person may open: their own role's, plus the other one when it was shared with them."""
    if not getattr(user, "is_authenticated", False):
        return []
    return [{"key": view["key"], "label": view["label"], "url": view["url"]}
            for view in ROLE_VIEWS if may_open_role_page(user, view["home_roles"], view["permission"])]


def other_role_views(user, current_path):
    """
    For a person with both views: the view they are not looking at, for the "Switch to ..." button.
    Empty for everyone with one view, so their pages do not change.
    """
    views = role_views_for(user)
    if len(views) < 2:
        return []
    current_keys = {view["key"] for view in ROLE_VIEWS if any(current_path == path or (path != "/" and current_path.startswith(path)) for path in view["paths"])}
    return [view for view in views if view["key"] not in current_keys]
