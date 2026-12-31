
from datetime import datetime, timedelta, time
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.habits.models import (
    Habit,
    HabitLog,
    HabitScheduleVersion,
    HabitScheduleDay,
)
from apps.gamification.models import XPTransaction


# ---------------------------------------
# CONFIGURATION
# ---------------------------------------

User = get_user_model()
user = User.objects.get(username="swastik")

today = timezone.localdate()
start_date = today - timedelta(days=44)

demo_habits = [
    {
        "name": "Demo: Daily Exercise",
        "weekdays": [0, 1, 2, 3, 4, 5, 6],
        "success_rate": 8,
    },
    {
        "name": "Demo: Reading",
        "weekdays": [0, 1, 2, 3, 4],
        "success_rate": 7,
    },
    {
        "name": "Demo: Running",
        "weekdays": [1, 3, 5],
        "success_rate": 6,
    },
    {
        "name": "Demo: Journaling",
        "weekdays": [0, 2, 4, 6],
        "success_rate": 9,
    },
]


# ---------------------------------------
# SEED DATABASE
# ---------------------------------------

with transaction.atomic():

    for index, config in enumerate(demo_habits):

        name = config["name"]

        # Create or retrieve demo habit
        habit, created = Habit.objects.get_or_create(
            name=name,
            owner=user,
            scope="PERSONAL",
            defaults={
                "created_by": user,
                "description": "Automatically generated demo habit.",
                "space": None,
                "is_active": True,
            },
        )

        habit.is_active = True
        habit.save(update_fields=["is_active"])

        # Backdate habit creation so charts show 45 days
        Habit.objects.filter(pk=habit.pk).update(
            created_at=timezone.make_aware(
                datetime.combine(start_date, time(9, 0))
            )
        )

        # Remove previous demo XP and logs
        XPTransaction.objects.filter(
            user=user,
            habit_log__habit=habit,
        ).delete()

        HabitLog.objects.filter(habit=habit, user=user).delete()

        # Recreate schedule history
        HabitScheduleVersion.objects.filter(habit=habit).delete()

        schedule = HabitScheduleVersion.objects.create(
            habit=habit,
            effective_from=start_date,
            created_by=user,
        )

        for weekday in config["weekdays"]:
            HabitScheduleDay.objects.create(
                schedule_version=schedule,
                weekday=weekday,
            )

        # Generate 45 days of completion history
        for day_offset in range(45):

            current_date = start_date + timedelta(days=day_offset)

            if current_date.weekday() not in config["weekdays"]:
                continue

            # Deterministic completion pattern
            completed = (
                (day_offset * 7 + index * 3) % 10
                < config["success_rate"]
            )

            completed_at = None

            if completed:
                completed_at = timezone.make_aware(
                    datetime.combine(current_date, time(12, 0))
                )

            log = HabitLog.objects.create(
                habit=habit,
                user=user,
                date=current_date,
                is_completed=completed,
                completed_at=completed_at,
            )

            # Award XP for completed habits
            if completed:

                xp_transaction = XPTransaction.objects.create(
                    user=user,
                    transaction_type="EARN",
                    source="HABIT_COMPLETION",
                    amount=10,
                    description=f"Completed {habit.name}",
                    habit_log=log,
                )

                # Backdate XP transaction for progression chart
                XPTransaction.objects.filter(
                    pk=xp_transaction.pk
                ).update(
                    created_at=completed_at
                )

        print(f"Seeded: {habit.name}")


print("\nDemo data successfully generated.")
print("Period:", start_date, "to", today)
print("Demo habits:", len(demo_habits))
print("XP balance:", sum(
    XPTransaction.objects.filter(
        user=user,
        transaction_type="EARN",
    ).values_list("amount", flat=True)
))
