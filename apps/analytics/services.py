
from datetime import timedelta
from collections import defaultdict
from datetime import timedelta

from django.utils import timezone

from apps.gamification.models import XPTransaction
from django.utils import timezone
from django.db.models import Q

from apps.streaks.services import get_streak_stats
from apps.habits.models import (
    Habit,
    HabitLog,
    HabitScheduleVersion,
)
from apps.gamification.services import (
    get_xp_balance,
    get_level_stats,
)


def _get_visible_habits(user, active_space):
    filters = Q(owner=user, scope="PERSONAL")

    if active_space is not None:
        filters |= Q(space=active_space, scope="SHARED")

    return Habit.objects.filter(
        filters,
        is_active=True,
    ).order_by("created_at")

def _get_historical_schedules(habits, today):
    """
    Return schedule versions for each habit, ordered chronologically.
    """
    habit_ids = [habit.id for habit in habits]

    versions = (
        HabitScheduleVersion.objects
        .filter(
            habit_id__in=habit_ids,
            effective_from__lte=today,
        )
        .prefetch_related("days")
        .order_by("habit_id", "effective_from")
    )

    schedule_map = defaultdict(list)

    for version in versions:
        schedule_map[version.habit_id].append({
            "effective_from": version.effective_from,
            "weekdays": {
                day.weekday for day in version.days.all()
            },
        })

    return schedule_map


def _get_schedule_for_date(schedule_versions, current_date):
    """
    Find the schedule applicable on a particular date.
    """
    applicable_schedule = None

    for version in schedule_versions:
        if version["effective_from"] <= current_date:
            applicable_schedule = version["weekdays"]
        else:
            break

    return applicable_schedule


def get_daily_completion_chart(user, habits, today):
    """
    Calculate daily completion percentages using scheduled
    habit-days as the denominator.
    """
    if not habits:
        return []

    schedule_map = _get_historical_schedules(habits, today)

    start_date = min(
        timezone.localdate(habit.created_at)
        for habit in habits
    )

    completed_logs = set(
        HabitLog.objects.filter(
            habit_id__in=[habit.id for habit in habits],
            user=user,
            is_completed=True,
            date__range=(start_date, today),
        ).values_list("habit_id", "date")
    )

    results = []
    current_date = start_date

    while current_date <= today:
        total = 0
        completed = 0

        for habit in habits:
            habit_start = timezone.localdate(habit.created_at)

            if current_date < habit_start:
                continue

            versions = schedule_map.get(habit.id, [])
            weekdays = _get_schedule_for_date(
                versions, current_date
            )

            if weekdays is None:
                continue

            if current_date.weekday() not in weekdays:
                continue

            total += 1

            if (habit.id, current_date) in completed_logs:
                completed += 1

        percentage = (
            round(completed / total * 100, 1)
            if total else None
        )

        results.append({
            "date": current_date.isoformat(),
            "label": current_date.strftime("%d %b"),
            "percentage": percentage,
            "completed": completed,
            "total": total,
        })

        current_date += timedelta(days=1)

    return results


def get_habit_completion_ranking(user, habits, today):
    """
    Calculate completion rates for individual visible habits.
    """
    if not habits:
        return []

    schedule_map = _get_historical_schedules(habits, today)

    completed_logs = set(
        HabitLog.objects.filter(
            habit_id__in=[habit.id for habit in habits],
            user=user,
            is_completed=True,
            date__lte=today,
        ).values_list("habit_id", "date")
    )

    results = []

    for habit in habits:
        start_date = timezone.localdate(habit.created_at)
        versions = schedule_map.get(habit.id, [])

        total = 0
        completed = 0
        current_date = start_date

        while current_date <= today:
            weekdays = _get_schedule_for_date(
                versions, current_date
            )

            if weekdays is not None and current_date.weekday() in weekdays:
                total += 1

                if (habit.id, current_date) in completed_logs:
                    completed += 1

            current_date += timedelta(days=1)

        rate = round(completed / total * 100, 1) if total else 0

        results.append({
            "id": habit.id,
            "name": habit.name,
            "completion_rate": rate,
            "completed": completed,
            "total": total,
        })

    results.sort(
        key=lambda item: (
            -item["completion_rate"],
            item["name"].lower(),
        )
    )

    return results


def get_xp_progression(user, today):
    """
    Calculate cumulative net XP over time and identify level-ups.

    Level 1 starts at 0 XP. Every additional 100 XP
    advances the user by one level.
    """
    transactions = list(
        XPTransaction.objects.filter(user=user)
        .order_by("created_at", "id")
        .values(
            "transaction_type",
            "amount",
            "created_at",
        )
    )

    if not transactions:
        return {
            "daily_xp": [],
            "level_ups": [],
        }

    transactions_by_date = defaultdict(list)

    for transaction in transactions:
        transaction_date = timezone.localtime(
            transaction["created_at"]
        ).date()

        transactions_by_date[transaction_date].append(
            transaction
        )

    start_date = min(transactions_by_date)

    balance = 0
    daily_xp = []
    level_ups = []

    current_date = start_date

    while current_date <= today:
        for transaction in transactions_by_date.get(
            current_date, []
        ):
            previous_balance = balance

            if transaction["transaction_type"] == "EARN":
                balance += transaction["amount"]
            else:
                balance -= transaction["amount"]

            previous_level = previous_balance // 100 + 1
            current_level = balance // 100 + 1

            if current_level > previous_level:
                for level in range(
                    previous_level + 1,
                    current_level + 1,
                ):
                    level_ups.append({
                        "date": current_date.isoformat(),
                        "level": level,
                        "xp": (level - 1) * 100,
                    })

        daily_xp.append({
            "date": current_date.isoformat(),
            "label": current_date.strftime("%d %b"),
            "xp": balance,
        })

        current_date += timedelta(days=1)

    return {
        "daily_xp": daily_xp,
        "level_ups": level_ups,
    }



def get_dashboard_data(user, active_space=None):
    today = timezone.localdate()

    habits = list(_get_visible_habits(user, active_space))
    habit_ids = [habit.id for habit in habits]

    versions = (
        HabitScheduleVersion.objects
        .filter(
            habit_id__in=habit_ids,
            effective_from__lte=today,
        )
        .prefetch_related("days")
        .order_by("habit_id", "-effective_from")
    )

    schedule_map = {}

    for version in versions:
        if version.habit_id not in schedule_map:
            schedule_map[version.habit_id] = [
                day.weekday for day in version.days.all()
            ]

    logs = HabitLog.objects.filter(
        habit_id__in=habit_ids,
        user=user,
        date=today,
    ).values("habit_id", "is_completed")

    log_map = {
        item["habit_id"]: item["is_completed"]
        for item in logs
    }

    # Calculate chart data once, outside the habit loop.
    daily_completion_stats = get_daily_completion_chart(
        user, habits, today
    )

    habit_completion_ranking = get_habit_completion_ranking(
        user, habits, today
    )

    xp_progression = get_xp_progression(user, today)

    result = []

    for habit in habits:
        scheduled_days = schedule_map.get(habit.id, [])
        completed = log_map.get(habit.id, False)

        streak = get_streak_stats(
            habit,
            user,
            as_of=today,
        )

        result.append({
            "id": habit.id,
            "name": habit.name,
            "description": habit.description,
            "scope": habit.scope,
            "scheduled_days": scheduled_days,
            "due_today": today.weekday() in scheduled_days,
            "completed_today": completed,
            "current_streak": streak["current_streak"],
            "longest_streak": streak["longest_streak"],
        })

    return {
        "date": today.isoformat(),
        "habits": result,
        "completed_count": sum(
            1 for habit in result
            if habit["completed_today"]
        ),
        "daily_completion_stats": daily_completion_stats,
        "habit_completion_ranking": habit_completion_ranking,
        "xp_progression": xp_progression["daily_xp"],
        "level_ups": xp_progression["level_ups"],
        **get_level_stats(user),
        "xp_balance": get_xp_balance(user),
    }

def get_weekly_analytics(user, active_space=None):
    today = timezone.localdate()
    week_start = today - timedelta(days=today.weekday())

    habits = list(_get_visible_habits(user, active_space))
    habit_ids = [habit.id for habit in habits]

    versions = (
        HabitScheduleVersion.objects
        .filter(
            habit_id__in=habit_ids,
            effective_from__lte=today,
        )
        .prefetch_related("days")
        .order_by("habit_id", "-effective_from")
    )

    versions_by_habit = {}

    for version in versions:
        versions_by_habit.setdefault(
            version.habit_id, []
        ).append({
            "effective_from": version.effective_from,
            "weekdays": {
                day.weekday for day in version.days.all()
            },
        })

    week_dates = [
        week_start + timedelta(days=offset)
        for offset in range((today - week_start).days + 1)
    ]

    logs = HabitLog.objects.filter(
        habit_id__in=habit_ids,
        user=user,
        date__range=(week_start, today),
        is_completed=True,
    ).values_list("habit_id", "date")

    completed_logs = set(logs)

    total = 0
    completed = 0
    daily_stats = []

    for current_date in week_dates:
        day_total = 0
        day_completed = 0

        for habit in habits:
            if current_date < timezone.localdate(habit.created_at):
                continue
            applicable_version = next(
                (
                    version
                    for version in versions_by_habit.get(habit.id, [])
                    if version["effective_from"] <= current_date
                ),
                None,
            )

            if applicable_version is None:
                continue

            if current_date.weekday() not in applicable_version["weekdays"]:
                continue

            day_total += 1

            if (habit.id, current_date) in completed_logs:
                day_completed += 1

        total += day_total
        completed += day_completed

        daily_stats.append({
            "day": current_date.strftime("%a"),
            "date": current_date,
            "total": day_total,
            "completed": day_completed,
        })

    completion_rate = (
        round((completed / total) * 100, 1)
        if total else 0
    )

    return {
        "weekly_total": total,
        "weekly_completed": completed,
        "completion_rate": completion_rate,
        "daily_stats": daily_stats,
    }
