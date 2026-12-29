from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """
    Custom user model for Duology.

    Extends Django's built-in authentication system
    with application-specific profile information.
    """

    email = models.EmailField(
        unique=True,
        help_text="Unique email address for this account."
    )

    display_name = models.CharField(
        max_length=80,
        blank=True,
        help_text="Name displayed throughout Duology."
    )

    def __str__(self):
        return self.display_name or self.username

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
