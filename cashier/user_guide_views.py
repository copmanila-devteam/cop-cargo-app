"""User guide pages: each signed-in person sees the steps for their own role only.

The general steps (signing in, getting help) are shown on the sign-in page instead,
through general_guide_steps, which needs no account.

The steps and pictures live in cashier/user_guide/, outside the static folder,
so a picture of another role's screens cannot be opened by typing its address.
"""
import json
from functools import lru_cache
from pathlib import Path

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from ops_reports.permissions import has_permission

GUIDE_FOLDER = Path(__file__).resolve().parent / "user_guide"
STEPS_FILE = GUIDE_FOLDER / "steps.json"
PICTURE_FOLDER = GUIDE_FOLDER / "img"
ROLE_SHOWN_TO_EVERYONE = "Everyone"
ROLE_NAME_BY_ACCOUNT_TYPE = {
    "PTR": "Pastor",
    "FI": "Finance",
    "LE": "Leader",
    "ACNT": "Accountant",
    "ADMIN": "Admin",
    "MGMT": "Management",
}


@lru_cache(maxsize=1)
def load_all_guide_roles():
    return json.loads(STEPS_FILE.read_text(encoding="utf-8"))["roles"]


def guide_role_names_for(user):
    """The guide roles a signed-in person may see: their own, never another role's."""
    role_names = []
    if not user.is_authenticated:
        return role_names
    own_role_name = "Admin" if user.is_superuser else ROLE_NAME_BY_ACCOUNT_TYPE.get(user.type)
    if own_role_name:
        role_names.append(own_role_name)
    # A person who serves as both Pastor and Cashier switches views, so they get both guides.
    if own_role_name == "Pastor" and has_permission(user, "release_vouchers"):
        role_names.append("Finance")
    if own_role_name == "Finance" and has_permission(user, "approve_bookings"):
        role_names.append("Pastor")
    return role_names


def guide_roles_for(user):
    allowed_role_names = guide_role_names_for(user)
    return [role for role in load_all_guide_roles() if role["name"] in allowed_role_names]


def reader_of(user):
    """Who is reading, for the greeting. Missing details are empty, never "None"."""
    own_role_names = guide_role_names_for(user)
    campus = getattr(user, "campus", None)
    return {
        "first_name": (user.first_name or "").strip(),
        "role": own_role_names[0] if own_role_names else "",
        "campus": campus.name if campus else "",
    }


def general_guide_roles():
    return [role for role in load_all_guide_roles() if role["name"] == ROLE_SHOWN_TO_EVERYONE]


def picture_ids_for(user):
    """Pictures of the general steps are open to all; role pictures only to that role."""
    visible_roles = general_guide_roles() + guide_roles_for(user)
    return {step["id"] for role in visible_roles for step in role["steps"]}


def private_response(response):
    response["Cache-Control"] = "private, max-age=3600"
    response["Vary"] = "Cookie"
    return response


@require_GET
@login_required
def user_guide_page(request):
    return private_response(render(request, "user_guide.html"))


@require_GET
def user_guide_steps(request):
    if not request.user.is_authenticated:
        return private_response(JsonResponse({"error": "Sign in to see the user guide."}, status=403))
    return private_response(JsonResponse({"reader": reader_of(request.user), "roles": guide_roles_for(request.user)}))


@require_GET
def general_guide_steps(request):
    """Signing in and getting help, for the sign-in page. Needs no account."""
    return JsonResponse({"roles": general_guide_roles()})


@require_GET
def user_guide_picture(request, step_id):
    # A phone picture ("<step>-phone") is shown to exactly the people who may see the step.
    if step_id.removesuffix("-phone") not in picture_ids_for(request.user):
        raise Http404("No such picture")
    picture_path = PICTURE_FOLDER / f"{step_id}.webp"
    if not picture_path.is_file():
        raise Http404("No such picture")
    return private_response(FileResponse(open(picture_path, "rb"), content_type="image/webp"))
