from django.utils import timezone
from django.db.models import Q
from apps.streaks.services import get_streak_stats
from apps.habits.models import Habit, HabitSchedule, HabitLog
from apps.relationships.models import SpaceMember
from apps.gamification.services import get_xp_balance
from datetime import timedelta
from django.db.models import Q
from apps.habits.models import HabitLog, HabitSchedule
from apps.gamification.services import get_level_stats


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

    # Fetch schedules for all these habits in one query.
    schedules = HabitSchedule.objects.filter(
        habit_id__in=habit_ids
    ).values("habit_id", "weekday")

    # Fetch only this user's logs for today.
    logs = HabitLog.objects.filter(
        habit_id__in=habit_ids,
        user=user,
        date=today
    ).values("habit_id", "is_completed")

    schedule_map = {}
    for item in schedules:
        schedule_map.setdefault(item["habit_id"], []).append(
            item["weekday"]
        )

    log_map = {
        item["habit_id"]: item["is_completed"]
        for item in logs
    }

    result = []

    for habit in habits:
        scheduled_days = schedule_map.get(habit.id, [])
        completed = log_map.get(habit.id, False)
        streak = get_streak_stats(habit, user, as_of=today)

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
        1 for habit in result if habit["completed_today"]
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
    ).prefetch_related("schedules")

    total = 0
    completed = 0

    daily_stats = []

    for offset in range((today - week_start).days + 1):
        current_date = week_start + timedelta(days=offset)

        day_total = 0
        day_completed = 0

        for habit in habits:
            scheduled = habit.schedules.filter(
                weekday=current_date.weekday()
            ).exists()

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
