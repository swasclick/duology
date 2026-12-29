
from django.db import models
from django.conf import settings


class Habit(models.Model):

    class Scope(models.TextChoices):
        PERSONAL = "PERSONAL", "Personal"
        SHARED = "SHARED", "Shared"

    name = models.CharField(max_length=100)

    description = models.TextField(blank=True)

    scope = models.CharField(
        max_length=10,
        choices=Scope.choices,
        default=Scope.PERSONAL
    )

    # The user who originally created the habit.
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="created_habits"
    )

    # Used only for personal habits.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="personal_habits",
        null=True,
        blank=True
    )

    # Used only for shared habits.
    space = models.ForeignKey(
        "relationships.Space",
        on_delete=models.CASCADE,
        related_name="habits",
        null=True,
        blank=True
    )

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        scope="PERSONAL",
                        owner__isnull=False,
                        space__isnull=True
                    )
                    |
                    models.Q(
                        scope="SHARED",
                        owner__isnull=True,
                        space__isnull=False
                    )
                ),
                name="valid_habit_scope_assignment"
            )
        ]

    def __str__(self):
        return self.name


class HabitSchedule(models.Model):

    class Weekday(models.IntegerChoices):
        MONDAY = 0, "Monday"
        TUESDAY = 1, "Tuesday"
        WEDNESDAY = 2, "Wednesday"
        THURSDAY = 3, "Thursday"
        FRIDAY = 4, "Friday"
        SATURDAY = 5, "Saturday"
        SUNDAY = 6, "Sunday"

    habit = models.ForeignKey(
        Habit,
        on_delete=models.CASCADE,
        related_name="schedules"
    )

    weekday = models.PositiveSmallIntegerField(
        choices=Weekday.choices
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["habit", "weekday"],
                name="unique_habit_schedule_day"
            )
        ]

    def __str__(self):
        return f"{self.habit.name} - {self.get_weekday_display()}"


class HabitLog(models.Model):

    habit = models.ForeignKey(
        Habit,
        on_delete=models.CASCADE,
        related_name="logs"
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="habit_logs"
    )

    date = models.DateField()

    is_completed = models.BooleanField(default=False)

    completed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date"]

        constraints = [
            models.UniqueConstraint(
                fields=["habit", "user", "date"],
                name="unique_user_habit_log_per_day"
            )
        ]

    def __str__(self):
        return f"{self.user} - {self.habit.name} - {self.date}"


class HabitScheduleVersion(models.Model):

    habit = models.ForeignKey(
        Habit,
        on_delete=models.CASCADE,
        related_name="schedule_versions"
    )

    # First date on which this schedule becomes applicable.
    effective_from = models.DateField()

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_habit_schedule_versions"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["effective_from"]

        constraints = [
            models.UniqueConstraint(
                fields=["habit", "effective_from"],
                name="unique_habit_schedule_version_date"
            )
        ]

    def __str__(self):
        return f"{self.habit.name} - {self.effective_from}"


class HabitScheduleDay(models.Model):

    schedule_version = models.ForeignKey(
        HabitScheduleVersion,
        on_delete=models.CASCADE,
        related_name="days"
    )

    weekday = models.PositiveSmallIntegerField(
        choices=HabitSchedule.Weekday.choices
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["schedule_version", "weekday"],
                name="unique_schedule_version_day"
            ),
            models.CheckConstraint(
                condition=models.Q(weekday__gte=0, weekday__lte=6),
                name="valid_schedule_version_weekday"
            )
        ]

    def __str__(self):
        return (
            f"{self.schedule_version.habit.name} - "
            f"{self.get_weekday_display()}"
        )
