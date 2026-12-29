
from django.db import transaction
from django.utils import timezone

from .models import Space, SpaceMember, SpaceInvitation


@transaction.atomic
def create_space(user, name="Our Space"):
    """
    Create a Space and make its creator the owner.
    """

    space = Space.objects.create(
        name=name,
        created_by=user
    )

    SpaceMember.objects.create(
        space=space,
        user=user,
        role=SpaceMember.Role.OWNER
    )

    return space


@transaction.atomic
def create_invitation(space_id, user):
    """
    Generate an invitation for another user to join a Space.
    """

    # Lock the Space to serialize membership-related operations.
    space = Space.objects.select_for_update().get(
        pk=space_id
    )

    # Only existing members can invite someone.
    is_member = SpaceMember.objects.filter(
        space=space,
        user=user
    ).exists()

    if not is_member:
        raise PermissionError(
            "You are not a member of this Space."
        )

    # Enforce the two-member limit.
    member_count = SpaceMember.objects.filter(
        space=space
    ).count()

    if member_count >= 2:
        raise ValueError(
            "This Space already has two members."
        )

    invitation = SpaceInvitation.objects.create(
        space=space,
        created_by=user
    )

    return invitation


@transaction.atomic
def accept_invitation(token, user):
    """
    Accept an invitation and join the associated Space.
    """

    # First identify which Space needs to be locked.
    invitation_info = (
        SpaceInvitation.objects
        .filter(token=token)
        .values("id", "space_id")
        .first()
    )

    if invitation_info is None:
        raise ValueError("Invalid invitation.")

    # Lock the Space first. All acceptance operations for
    # this Space must acquire this lock before adding members.
    space = Space.objects.select_for_update().get(
        pk=invitation_info["space_id"]
    )

    # Lock and re-fetch the invitation after acquiring the
    # Space lock so its status cannot be accepted concurrently.
    invitation = (
        SpaceInvitation.objects
        .select_for_update()
        .get(pk=invitation_info["id"])
    )

    if not invitation.is_valid():
        raise ValueError(
            "This invitation is expired or already used."
        )

    if SpaceMember.objects.filter(
        space=space,
        user=user
    ).exists():
        raise ValueError(
            "You are already a member of this Space."
        )

    member_count = SpaceMember.objects.filter(
        space=space
    ).count()

    if member_count >= 2:
        raise ValueError(
            "This Space already has two members."
        )

    # Add the invited user.
    membership = SpaceMember.objects.create(
        space=space,
        user=user,
        role=SpaceMember.Role.MEMBER
    )

    # Mark the invitation as used.
    invitation.accepted_by = user
    invitation.accepted_at = timezone.now()

    invitation.save(
        update_fields=["accepted_by", "accepted_at"]
    )

    return membership
