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


def _get_schedule_version(habit, target_date):
    """
    Return the schedule version applicable on target_date.
    """

    version = (
        HabitScheduleVersion.objects
        .filter(
            habit=habit,
            effective_from__lte=target_date
        )
        .order_by("-effective_from")
        .first()
    )

    if version is None:
        raise ValueError(
            "No schedule exists for this date."
        )

    return version


def _create_schedule_version(
    habit,
    user,
    weekdays,
    effective_from=None,
    allow_today=False
):
    """
    Create a new immutable schedule version.
    """

    today = timezone.localdate()

    if effective_from is None:
        effective_from = today + timedelta(days=1)

    if allow_today:
        if effective_from < today:
            raise ValueError("Cannot create a schedule in the past.")
    else:
        if effective_from <= today:
            raise ValueError(
                "Schedule changes must take effect from a future date."
            )

    # Normalize and validate weekdays.
    if isinstance(weekdays, (str, bytes)):
        raise ValueError("Weekdays must be a collection of integers.")

    try:
        normalized_days = [int(day) for day in weekdays]
    except (TypeError, ValueError):
        raise ValueError("Invalid weekday values.")

    if any(day < 0 or day > 6 for day in normalized_days):
        raise ValueError("Weekdays must be between 0 and 6.")

    if len(normalized_days) != len(set(normalized_days)):
        raise ValueError("Duplicate weekdays are not allowed.")

    # Prevent two versions from having the same effective date.
    if HabitScheduleVersion.objects.filter(
        habit=habit,
        effective_from=effective_from
    ).exists():
        raise ValueError(
            "A schedule version already exists for this date."
        )

    version = HabitScheduleVersion.objects.create(
        habit=habit,
        effective_from=effective_from,
        created_by=user
    )

    HabitScheduleDay.objects.bulk_create([
        HabitScheduleDay(
            schedule_version=version,
            weekday=day
        )
        for day in normalized_days
    ])

    return version

@transaction.atomic
def create_initial_schedule(habit, user, weekdays):
    return _create_schedule_version(
        habit=habit,
        user=user,
        weekdays=weekdays,
        effective_from=timezone.localdate(),
        allow_today=True
    )

@transaction.atomic
def set_habit_schedule(
    habit_id,
    user,
    weekdays,
    effective_from=None
):
    """
    Create a new schedule version without modifying old versions.
    """

    habit = _get_authorized_habit(habit_id, user)

    return _create_schedule_version(
        habit=habit,
        user=user,
        weekdays=weekdays,
        effective_from=effective_from
    )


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
    # Verify using the historically applicable schedule.
    is_scheduled = _is_habit_scheduled(
        habit,
        completion_date
    )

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

@transaction.atomic
def update_habit(
    habit_id,
    user,
    name,
    description,
    weekdays,
    effective_from=None
):
    habit = _get_authorized_habit(habit_id, user)

    today = timezone.localdate()

    # Update habit details.
    habit.name = name
    habit.description = description

    habit.save(
        update_fields=["name", "description", "updated_at"]
    )

    # Validate weekdays.
    if isinstance(weekdays, (str, bytes)):
        raise ValueError("Weekdays must be a collection of integers.")

    try:
        normalized_days = [int(day) for day in weekdays]
    except (TypeError, ValueError):
        raise ValueError("Invalid weekday values.")

    if any(day < 0 or day > 6 for day in normalized_days):
        raise ValueError("Weekdays must be between 0 and 6.")

    if len(normalized_days) != len(set(normalized_days)):
        raise ValueError("Duplicate weekdays are not allowed.")

    # Find a schedule version effective today.
    version = HabitScheduleVersion.objects.filter(
        habit=habit,
        effective_from=today
    ).first()

    if version:
        # Update today's version without creating a duplicate.
        version.days.all().delete()

        HabitScheduleDay.objects.bulk_create([
            HabitScheduleDay(
                schedule_version=version,
                weekday=day
            )
            for day in normalized_days
        ])

    else:
        # Create a new version effective today.
        _create_schedule_version(
            habit=habit,
            user=user,
            weekdays=normalized_days,
            effective_from=today,
            allow_today=True
        )

    return habit




@transaction.atomic
def archive_habit(habit_id, user):
    habit = _get_authorized_habit(habit_id, user)

    habit.is_active = False
    habit.save(update_fields=["is_active", "updated_at"])

    return habit

def _is_habit_scheduled(habit, target_date):
    """
    Check whether a habit is scheduled on a particular date,
    using the schedule version applicable on that date.
    """

    version = _get_schedule_version(habit, target_date)

    return version.days.filter(
        weekday=target_date.weekday()
    ).exists()