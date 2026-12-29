
from datetime import timedelta

from django.utils import timezone


def get_streak_stats(habit, user, as_of=None):
    """
    Calculate current and longest streaks for a user
    completing a particular habit.

    Streaks count consecutive scheduled completions,
    not consecutive calendar days.
    """

    evaluation_date = as_of or timezone.localdate()

    # Get the weekdays on which this habit is scheduled.
    scheduled_weekdays = set(
        habit.schedules.values_list("weekday", flat=True)
    )

    if not scheduled_weekdays:
        return {
            "current_streak": 0,
            "longest_streak": 0,
        }

    # Find the date on which the habit was created.
    start_date = timezone.localdate(habit.created_at)

    # Fetch all completed logs for this user and habit.
    completed_dates = set(
        habit.logs.filter(
            user=user,
            is_completed=True,
            date__gte=start_date,
            date__lte=evaluation_date,
        ).values_list("date", flat=True)
    )

    # If today is scheduled but not completed, do not
    # break the streak until the day has ended.
    cutoff_date = evaluation_date

    if (
        evaluation_date == timezone.localdate()
        and evaluation_date.weekday() in scheduled_weekdays
        and evaluation_date not in completed_dates
    ):
        cutoff_date -= timedelta(days=1)

    # Generate all scheduled dates up to the cutoff.
    scheduled_dates = []

    current_date = start_date

    while current_date <= cutoff_date:
        if current_date.weekday() in scheduled_weekdays:
            scheduled_dates.append(current_date)

        current_date += timedelta(days=1)

    # Calculate the longest streak.
    longest_streak = 0
    running_streak = 0

    for scheduled_date in scheduled_dates:
        if scheduled_date in completed_dates:
            running_streak += 1
            longest_streak = max(
                longest_streak,
                running_streak
            )
        else:
            running_streak = 0

    # Calculate the current streak by moving backwards
    # from the latest scheduled date.
    current_streak = 0

    for scheduled_date in reversed(scheduled_dates):
        if scheduled_date in completed_dates:
            current_streak += 1
        else:
            break

    return {
        "current_streak": current_streak,
        "longest_streak": longest_streak,
    }
