from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.relationships.models import SpaceMember
from apps.gamification.services import award_habit_xp, revoke_habit_xp

from .models import (
    Habit,
    HabitLog,
    HabitScheduleVersion,
    HabitScheduleDay,
)

def _get_authorized_habit(habit_id, user):
    """
    Fetch a habit and verify that the user can access it.
    """

    habit = (
        Habit.objects
        .select_for_update()
        .get(pk=habit_id)
    )

    if habit.scope == Habit.Scope.PERSONAL:
        if habit.owner_id != user.id:
            raise PermissionError(
                "You do not own this personal habit."
            )

    elif habit.scope == Habit.Scope.SHARED:
        is_member = SpaceMember.objects.filter(
            space=habit.space,
            user=user
        ).exists()

        if not is_member:
            raise PermissionError(
                "You are not a member of this Space."
            )

    else:
        raise ValueError("Invalid habit scope.")

    if not habit.is_active:
        raise ValueError("This habit is inactive.")

    return habit


@transaction.atomic
def complete_habit(habit_id, user, date=None, xp_amount=10):
    """
    Mark a habit as completed for a user on a given date.
    Award XP only once for that HabitLog.
    """

    habit = _get_authorized_habit(habit_id, user)

    completion_date = date or timezone.localdate()

    if completion_date > timezone.localdate():
        raise ValueError("Cannot complete a habit in the future.")

    # Verify that the selected date is scheduled.
    is_scheduled = habit.schedules.filter(
        weekday=completion_date.weekday()
    ).exists()

    if not is_scheduled:
        raise ValueError(
            "This habit is not scheduled for that day."
        )

    # Get the existing log or create one.
    log, created = HabitLog.objects.get_or_create(
        habit=habit,
        user=user,
        date=completion_date
    )

    # Mark it completed.
    if not log.is_completed:
        log.is_completed = True
        log.completed_at = timezone.now()

        log.save(
            update_fields=[
                "is_completed",
                "completed_at",
                "updated_at"
            ]
        )

    # Award XP. The XP service prevents duplicate rewards.
    award_habit_xp(log, amount=xp_amount)

    return log


@transaction.atomic
def undo_habit_completion(habit_id, user, date):
    """
    Mark a previously completed habit as incomplete.

    Existing XP transactions are retained.
    """

    habit = _get_authorized_habit(habit_id, user)

    log = (
        HabitLog.objects
        .select_for_update()
        .filter(
            habit=habit,
            user=user,
            date=date
        )
        .first()
    )

    if log is None:
        raise ValueError("No completion record exists for this date.")

    if log.is_completed:
        log.is_completed = False
        log.completed_at = None
        revoke_habit_xp(log)
        log.save(
            update_fields=[
                "is_completed",
                "completed_at",
                "updated_at"
            ]
        )

    return log


from django.db import transaction

from apps.habits.models import HabitSchedule


@transaction.atomic
def update_habit(habit_id, user, name, description, weekdays):
    habit = _get_authorized_habit(habit_id, user)

    habit.name = name
    habit.description = description
    habit.save(update_fields=["name", "description", "updated_at"])

    # Replace the existing schedule.
    habit.schedules.all().delete()

    HabitSchedule.objects.bulk_create([
        HabitSchedule(
            habit=habit,
            weekday=int(day),
        )
        for day in weekdays
    ])

    return habit


@transaction.atomic
def archive_habit(habit_id, user):
    habit = _get_authorized_habit(habit_id, user)

    habit.is_active = False
    habit.save(update_fields=["is_active", "updated_at"])

    return habit
