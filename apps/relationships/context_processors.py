
from django.db.models.functions import Lower

from apps.relationships.models import SpaceMember


def get_active_space_for_request(request):
    if not request.user.is_authenticated:
        return None

    memberships = list(
        SpaceMember.objects
        .filter(user=request.user)
        .select_related("space")
        .order_by(Lower("space__name"), "space__id")
    )

    spaces = [membership.space for membership in memberships]
    selected_id = request.session.get("active_space_id")

    active_space = next(
        (space for space in spaces if str(space.id) == str(selected_id)),
        None,
    )

    if active_space is None and spaces:
        active_space = spaces[0]
        request.session["active_space_id"] = active_space.id

    if active_space is None:
        request.session.pop("active_space_id", None)

    return active_space


def active_space(request):
    if not request.user.is_authenticated:
        return {
            "available_spaces": [],
            "active_space": None,
        }

    memberships = (
        SpaceMember.objects
        .filter(user=request.user)
        .select_related("space")
        .order_by(Lower("space__name"), "space__id")
    )

    return {
        "available_spaces": [membership.space for membership in memberships],
        "active_space": get_active_space_for_request(request),
    }
