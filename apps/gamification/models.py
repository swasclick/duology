
from django.db import models
from django.conf import settings


class XPTransaction(models.Model):

    class TransactionType(models.TextChoices):
        EARN = "EARN", "Earned"
        SPEND = "SPEND", "Spent"

    class Source(models.TextChoices):
        HABIT_COMPLETION = "HABIT_COMPLETION", "Habit Completion"
        CHALLENGE = "CHALLENGE", "Challenge"
        ACHIEVEMENT = "ACHIEVEMENT", "Achievement"
        REWARD = "REWARD", "Reward"
        BONUS = "BONUS", "Bonus"
        ADJUSTMENT = "ADJUSTMENT", "Manual Adjustment"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="xp_transactions"
    )

    transaction_type = models.CharField(
        max_length=10,
        choices=TransactionType.choices
    )

    source = models.CharField(
        max_length=30,
        choices=Source.choices
    )

    amount = models.PositiveIntegerField()

    description = models.CharField(
        max_length=255,
        blank=True
    )

    # A habit completion can generate at most one XP transaction.
    habit_log = models.ForeignKey(
    "habits.HabitLog",
    on_delete=models.SET_NULL,
    null=True,
    blank=True,
    related_name="xp_transactions",
)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.user} | {self.transaction_type} "
            f"{self.amount} XP | {self.source}"
        )
