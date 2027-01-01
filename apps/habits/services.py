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
from datetime import date, timedelta
import calendar
from django.db.models import Sum
from apps.gamification.models import XPTransaction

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



@transaction.atomic
def _create_schedule_version(
    habit,
    user,
    weekdays,
    effective_from=None,
    allow_today=True,
):
    """
    Create a schedule version.

    By default, schedules become effective immediately.
    Past dates are never allowed.
    """

    today = timezone.localdate()

    if effective_from is None:
        effective_from = today

    if effective_from < today:
        raise ValueError("Cannot create a schedule in the past.")

    if not allow_today and effective_from <= today:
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

    # Prevent duplicate effective dates.
    if HabitScheduleVersion.objects.filter(
        habit=habit,
        effective_from=effective_from,
    ).exists():
        raise ValueError(
            "A schedule version already exists for this date."
        )

    version = HabitScheduleVersion.objects.create(
        habit=habit,
        effective_from=effective_from,
        created_by=user,
    )

    HabitScheduleDay.objects.bulk_create([
        HabitScheduleDay(
            schedule_version=version,
            weekday=day,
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
def set_habit_schedule(habit_id, user, weekdays, effective_from=None):
    habit = _get_authorized_habit(habit_id, user)

    today = timezone.localdate()

    if effective_from is None:
        effective_from = today + timedelta(days=1)

    if effective_from <= today:
        raise ValueError(
            "Updated schedules must take effect from tomorrow."
        )

    # Remove every pending future version.
    # Historical and currently effective versions remain untouched.
    HabitScheduleVersion.objects.filter(
        habit=habit,
        effective_from__gt=today
    ).delete()

    # Create the new pending version.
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

    # Check whether this completion finishes a challenge.
    from apps.challenges.services import (
        check_first_to_target_challenges,
    )

    check_first_to_target_challenges(log)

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



@transaction.atomic
def update_habit(
    habit_id,
    user,
    name,
    description,
    weekdays,
    effective_from=None,
    scope=None,
    space=None,
):
    # Check authorization first.
    authorized_habit = _get_authorized_habit(habit_id, user)

    # Lock the habit to prevent concurrent schedule updates.
    habit = Habit.objects.select_for_update().get(
        pk=authorized_habit.pk
    )

    today = timezone.localdate()

    # Validate scope and destination Space.
    new_scope = scope if scope is not None else habit.scope

    if new_scope == Habit.Scope.PERSONAL:
        new_owner = user
        new_space = None

    elif new_scope == Habit.Scope.SHARED:
        if space is None:
            raise ValueError("Select a Space for this shared habit.")

        if not SpaceMember.objects.filter(
            space=space,
            user=user,
        ).exists():
            raise PermissionError(
                "You are not a member of the selected Space."
            )

        new_owner = None
        new_space = space

    else:
        raise ValueError("Invalid habit scope.")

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

    # Schedule changes take effect today by default.
    schedule_date = effective_from or today

    if schedule_date < today:
        raise ValueError("Cannot change a schedule in the past.")

    # Update habit details and ownership.
    habit.name = name
    habit.description = description
    habit.scope = new_scope
    habit.owner = new_owner
    habit.space = new_space

    habit.save(
        update_fields=[
            "name",
            "description",
            "scope",
            "owner",
            "space",
            "updated_at",
        ]
    )

    # Remove the existing version for this date and any
    # future versions superseded by the new schedule.
    #
    # Versions before schedule_date remain untouched.
    HabitScheduleVersion.objects.filter(
        habit=habit,
        effective_from__gte=schedule_date,
    ).delete()

    # Create the replacement schedule.
    _create_schedule_version(
        habit=habit,
        user=user,
        weekdays=normalized_days,
        effective_from=schedule_date,
        allow_today=True,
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
    
    
def get_habit_stats(habit, target_user, month_start):
    """
    Calculate one user's statistics for a habit.

    Uses historical schedule versions and individual HabitLog records.
    """

    today = timezone.localdate()
    created_date = timezone.localtime(habit.created_at).date()

    month_end = date(
        month_start.year,
        month_start.month,
        calendar.monthrange(month_start.year, month_start.month)[1],
    )

    # Load historical schedule versions.
    versions = list(
        HabitScheduleVersion.objects
        .filter(
            habit=habit,
            effective_from__lte=today,
        )
        .prefetch_related("days")
        .order_by("effective_from")
    )

    schedule_data = [
        (
            version.effective_from,
            set(version.days.values_list("weekday", flat=True)),
        )
        for version in versions
    ]

    def is_scheduled(target_date):
        applicable_days = None

        for effective_from, weekdays in schedule_data:
            if effective_from <= target_date:
                applicable_days = weekdays
            else:
                break

        return (
            applicable_days is not None
            and target_date.weekday() in applicable_days
        )

    # Fetch this user's completed dates.
    completed_dates = set(
        HabitLog.objects.filter(
            habit=habit,
            user=target_user,
            is_completed=True,
            date__gte=created_date,
            date__lte=today,
        ).values_list("date", flat=True)
    )

    # Calculate average completion rate.
    scheduled_count = 0
    completed_count = 0

    current_date = created_date

    while current_date <= today:
        if is_scheduled(current_date):
            scheduled_count += 1

            if current_date in completed_dates:
                completed_count += 1

        current_date += timedelta(days=1)

    completion_rate = (
        round(completed_count / scheduled_count * 100, 1)
        if scheduled_count
        else 0
    )

    # Calculate net XP earned from this habit.
    xp_transactions = XPTransaction.objects.filter(
        user=target_user,
        habit_log__habit=habit,
    )

    earned_xp = (
        xp_transactions
        .filter(transaction_type="EARN")
        .aggregate(total=Sum("amount"))["total"]
        or 0
    )

    spent_xp = (
        xp_transactions
        .filter(transaction_type="SPEND")
        .aggregate(total=Sum("amount"))["total"]
        or 0
    )

    # Build the selected month's calendar.
    calendar_days = []
    current_date = month_start

    while current_date <= month_end:

        if current_date < created_date:
            status = "not_started"

        elif current_date > today:
            status = "future"

        elif not is_scheduled(current_date):
            status = "not_scheduled"

        elif current_date in completed_dates:
            status = "completed"

        else:
            status = "missed"

        calendar_days.append({
            "date": current_date.isoformat(),
            "day": current_date.day,
            "status": status,
        })

        current_date += timedelta(days=1)

    return {
        "average_completion_rate": completion_rate,
        "scheduled_days": scheduled_count,
        "completed_days": completed_count,
        "xp_earned": earned_xp - spent_xp,
        "month": month_start.strftime("%Y-%m"),
        "calendar": calendar_days,
    }
