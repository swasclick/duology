
from datetime import timedelta

from django.utils import timezone
from django.db.models import Q

from apps.streaks.services import get_streak_stats
from apps.habits.models import (
    Habit,
    HabitLog,
    HabitScheduleVersion,
)
from apps.relationships.models import SpaceMember
from apps.gamification.services import (
    get_xp_balance,
    get_level_stats,
)


def get_dashboard_data(user):
    today = timezone.localdate()

    # Find the Spaces this user belongs to.
    space_ids = SpaceMember.objects.filter(
        user=user
    ).values_list("space_id", flat=True)

    # Fetch personal and shared habits.
    habits = Habit.objects.filter(
        Q(owner=user) | Q(space_id__in=space_ids),
        is_active=True
    ).distinct().order_by("created_at")

    habit_ids = [habit.id for habit in habits]

    # Fetch schedule versions applicable up to today.
    versions = (
        HabitScheduleVersion.objects
        .filter(
            habit_id__in=habit_ids,
            effective_from__lte=today
        )
        .prefetch_related("days")
        .order_by("habit_id", "-effective_from")
    )

    # Latest applicable schedule version for each habit.
    schedule_map = {}

    for version in versions:
        if version.habit_id not in schedule_map:
            schedule_map[version.habit_id] = [
                day.weekday for day in version.days.all()
            ]

    # Fetch this user's completion logs for today.
    logs = HabitLog.objects.filter(
        habit_id__in=habit_ids,
        user=user,
        date=today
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
            as_of=today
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


def get_weekly_analytics(user):
    today = timezone.localdate()

    week_start = today - timedelta(days=today.weekday())

    space_ids = SpaceMember.objects.filter(
        user=user
    ).values_list("space_id", flat=True)

    habits = Habit.objects.filter(
        Q(owner=user, scope="PERSONAL") |
        Q(space_id__in=space_ids, scope="SHARED"),
        is_active=True,
    )

    habit_ids = list(habits.values_list("id", flat=True))

    # Fetch all historical schedule versions relevant to this week.
    versions = (
        HabitScheduleVersion.objects
        .filter(
            habit_id__in=habit_ids,
            effective_from__lte=today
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
            }
        })

    total = 0
    completed = 0

    daily_stats = []

    for offset in range((today - week_start).days + 1):
        current_date = week_start + timedelta(days=offset)

        day_total = 0
        day_completed = 0

        for habit in habits:
            # Find the schedule version applicable on this date.
            applicable_version = next(
                (
                    version
                    for version in versions_by_habit.get(
                        habit.id, []
                    )
                    if version["effective_from"] <= current_date
                ),
                None
            )

            if applicable_version is None:
                continue

            scheduled = (
                current_date.weekday()
                in applicable_version["weekdays"]
            )

            if not scheduled:
                continue

            day_total += 1

            is_completed = HabitLog.objects.filter(
                habit=habit,
                user=user,
                date=current_date,
                is_completed=True,
            ).exists()

            if is_completed:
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
