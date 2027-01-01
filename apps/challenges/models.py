
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db.models import Q, F


class Challenge(models.Model):

    class Type(models.TextChoices):
        MOST_COMPLETIONS = (
            "MOST_COMPLETIONS",
            "Most Completions"
        )
        HIGHEST_CONSISTENCY = (
            "HIGHEST_CONSISTENCY",
            "Highest Consistency"
        )
        LONGEST_STREAK = (
            "LONGEST_STREAK",
            "Longest Streak"
        )
        FIRST_TO_TARGET = (
            "FIRST_TO_TARGET",
            "First to Target"
        )
        PERFECT_WEEK = (
            "PERFECT_WEEK",
            "Perfect Week"
        )

    class Status(models.TextChoices):
        UPCOMING = "UPCOMING", "Upcoming"
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    # Shared Space hosting the challenge.
    space = models.ForeignKey(
        "relationships.Space",
        on_delete=models.CASCADE,
        related_name="challenges"
    )

    name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    challenge_type = models.CharField(
        max_length=30,
        choices=Type.choices
    )

    # Challenge duration.
    start_date = models.DateField()

    end_date = models.DateField()

    # Used by FIRST_TO_TARGET.
    target = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=15,
        choices=Status.choices,
        default=Status.UPCOMING
    )

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_challenges"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="valid_challenge_date_range"
            )
        ]

    def clean(self):
        super().clean()

        if (
            self.challenge_type == self.Type.FIRST_TO_TARGET
            and (self.target is None or self.target <= 0)
        ):
            raise ValidationError({
                "target": "A positive target is required."
            })

        if (
            self.challenge_type != self.Type.FIRST_TO_TARGET
            and self.target is not None
        ):
            raise ValidationError({
                "target": "Target is only applicable to First to Target."
            })

    def __str__(self):
        return f"{self.name} - {self.space.name}"


class ChallengeHabit(models.Model):
    """
    Habits selected for a particular challenge.
    Only shared habits belonging to the challenge's Space are allowed.
    """

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="challenge_habits"
    )

    habit = models.ForeignKey(
        "habits.Habit",
        on_delete=models.PROTECT,
        related_name="challenge_entries"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["challenge", "habit"],
                name="unique_habit_per_challenge"
            )
        ]

    def clean(self):
        super().clean()

        if not self.challenge_id or not self.habit_id:
            return

        if self.habit.scope != "SHARED":
            raise ValidationError(
                "Only shared habits can be included in challenges."
            )

        if self.habit.space_id != self.challenge.space_id:
            raise ValidationError(
                "The habit must belong to the challenge's Shared Space."
            )

    def __str__(self):
        return f"{self.challenge.name} - {self.habit.name}"


class ChallengeParticipant(models.Model):
    """
    Members participating in a challenge.
    """

    challenge = models.ForeignKey(
        Challenge,
        on_delete=models.CASCADE,
        related_name="participants"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="challenge_participations"
    )

    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["challenge", "user"],
                name="unique_challenge_participant"
            )
        ]

    def clean(self):
        super().clean()

        if not self.challenge_id or not self.user_id:
            return

        from apps.relationships.models import SpaceMember

        is_member = SpaceMember.objects.filter(
            space_id=self.challenge.space_id,
            user_id=self.user_id
        ).exists()

        if not is_member:
            raise ValidationError(
                "Participant must belong to the challenge's Shared Space."
            )

    def __str__(self):
        return f"{self.user} - {self.challenge.name}"
