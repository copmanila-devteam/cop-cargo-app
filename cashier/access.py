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
