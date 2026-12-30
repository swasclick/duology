
from datetime import timedelta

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
