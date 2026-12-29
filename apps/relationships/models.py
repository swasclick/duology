
from django.db import models
from django.conf import settings
import uuid

from django.utils import timezone
from datetime import timedelta

class Space(models.Model):
    """
    Represents a shared workspace for users.
    """

    name = models.CharField(
        max_length=100,
        default="Our Space"
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="spaces_created"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    def __str__(self):
        return self.name

    class Meta:
        ordering = ["-created_at"]


class SpaceMember(models.Model):
    """
    Connects users to shared Spaces.
    """

    class Role(models.TextChoices):
        OWNER = "OWNER", "Owner"
        MEMBER = "MEMBER", "Member"

    space = models.ForeignKey(
        Space,
        on_delete=models.CASCADE,
        related_name="members"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="space_memberships"
    )

    role = models.CharField(
        max_length=10,
        choices=Role.choices,
        default=Role.MEMBER
    )

    joined_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["space", "user"],
                name="unique_space_membership"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.space} ({self.role})"


def invitation_expiry():
    return timezone.now() + timedelta(days=7)


class SpaceInvitation(models.Model):
    """
    A single-use invitation to join a Space.
    """

    space = models.ForeignKey(
        Space,
        on_delete=models.CASCADE,
        related_name="invitations"
    )

    token = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False
    )

    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="sent_space_invitations"
    )

    accepted_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="accepted_space_invitations"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField(
        default=invitation_expiry
    )

    accepted_at = models.DateTimeField(
        null=True,
        blank=True
    )

    def is_valid(self):
        return (
            self.accepted_at is None
            and self.expires_at > timezone.now()
        )

    def __str__(self):
        return f"Invitation for {self.space.name}"
