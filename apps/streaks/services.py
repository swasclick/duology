
from datetime import timedelta

from django.utils import timezone


def get_streak_stats(habit, user, as_of=None):
    """
    Calculate current and longest streaks using historically
    applicable schedule versions.

    Streaks count consecutive scheduled completions,
    not consecutive calendar days.
    """

    evaluation_date = as_of or timezone.localdate()

    start_date = timezone.localdate(habit.created_at)

    if start_date > evaluation_date:
        return {
            "current_streak": 0,
            "longest_streak": 0,
        }

    # Fetch all schedule versions applicable up to the
    # evaluation date, including their weekdays.
    versions = list(
        habit.schedule_versions
        .filter(effective_from__lte=evaluation_date)
        .prefetch_related("days")
        .order_by("effective_from")
    )

    if not versions:
        return {
            "current_streak": 0,
            "longest_streak": 0,
        }

    # Convert versions into (effective_date, weekdays) pairs.
    version_data = [
    (
        version.effective_from,
        {day.weekday for day in version.days.all()}
    )
    for version in versions
]

    # Fetch completed logs.
    completed_dates = set(
        habit.logs.filter(
            user=user,
            is_completed=True,
            date__gte=start_date,
            date__lte=evaluation_date,
        ).values_list("date", flat=True)
    )

    # Generate scheduled dates using the version applicable
    # to each individual calendar date.
    scheduled_dates = []

    version_index = 0
    current_weekdays = set()

    current_date = start_date

    while current_date <= evaluation_date:

        # Advance to the latest version effective on this date.
        while (
            version_index < len(version_data)
            and version_data[version_index][0] <= current_date
        ):
            current_weekdays = version_data[version_index][1]
            version_index += 1

        if current_date.weekday() in current_weekdays:
            scheduled_dates.append(current_date)

        current_date += timedelta(days=1)

    # If today is scheduled but incomplete, do not break
    # the current streak until the day has ended.
    cutoff_date = evaluation_date

    if (
        evaluation_date == timezone.localdate()
        and evaluation_date in scheduled_dates
        and evaluation_date not in completed_dates
    ):
        cutoff_date -= timedelta(days=1)

    scheduled_dates = [
        date for date in scheduled_dates
        if date <= cutoff_date
    ]

    # Calculate longest streak.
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

    # Calculate current streak.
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
