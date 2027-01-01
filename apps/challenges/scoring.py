
from datetime import timedelta

from django.utils import timezone

from apps.habits.models import (
    HabitLog,
    HabitScheduleVersion,
)

from .models import Challenge, ChallengeHabit, ChallengeParticipant


def get_scheduled_dates(habit, start_date, end_date):
    """
    Return all dates on which a habit was scheduled
    during the challenge period.

    Uses the historically applicable schedule version.
    """

    versions = list(
        HabitScheduleVersion.objects
        .filter(
            habit=habit,
            effective_from__lte=end_date,
        )
        .prefetch_related("days")
        .order_by("effective_from")
    )

    schedule_data = [
        (
            version.effective_from,
            set(
                version.days.values_list(
                    "weekday",
                    flat=True,
                )
            ),
        )
        for version in versions
    ]

    scheduled_dates = set()
    current_date = start_date

    while current_date <= end_date:
        applicable_days = None

        for effective_from, weekdays in schedule_data:
            if effective_from <= current_date:
                applicable_days = weekdays
            else:
                break

        if (
            applicable_days is not None
            and current_date.weekday() in applicable_days
        ):
            scheduled_dates.add(current_date)

        current_date += timedelta(days=1)

    return scheduled_dates


def get_challenge_data(challenge):
    """
    Prepare scheduled dates and completion records
    for every participant and selected habit.
    """

    participants = list(
        ChallengeParticipant.objects
        .filter(challenge=challenge)
        .select_related("user")
    )

    habits = list(
        ChallengeHabit.objects
        .filter(challenge=challenge)
        .select_related("habit")
    )

    data = {}

    for participant in participants:
        user_id = participant.user_id

        data[user_id] = {
            "user": participant.user,
            "completed": 0,
            "scheduled": 0,
            "perfect_weeks": 0,
            "longest_streak": 0,
            "current_streak": 0,
            "target_reached": False,
            "target_reached_date": None,
        }

        all_scheduled = set()
        all_completed = set()

        for challenge_habit in habits:
            habit = challenge_habit.habit

            scheduled_dates = get_scheduled_dates(
                habit,
                challenge.start_date,
                challenge.end_date,
            )

            completed_dates = set(
                HabitLog.objects.filter(
                    habit=habit,
                    user_id=user_id,
                    date__in=scheduled_dates,
                    is_completed=True,
                ).values_list("date", flat=True)
            )

            data[user_id]["scheduled"] += len(scheduled_dates)
            data[user_id]["completed"] += len(completed_dates)

            all_scheduled.update(
                (habit.id, day)
                for day in scheduled_dates
            )

            all_completed.update(
                (habit.id, day)
                for day in completed_dates
            )

        data[user_id]["scheduled_instances"] = all_scheduled
        data[user_id]["completed_instances"] = all_completed

        data[user_id]["longest_streak"] = calculate_longest_streak(
            all_scheduled,
            all_completed,
        )

        data[user_id]["perfect_weeks"] = calculate_perfect_weeks(
            all_scheduled,
            all_completed,
        )

        data[user_id]["target_reached"] = (
            data[user_id]["completed"] >= (challenge.target or 0)
            if challenge.challenge_type == Challenge.Type.FIRST_TO_TARGET
            else False
        )

    return data



def calculate_longest_streak(scheduled, completed):
    """
    A streak advances when every habit scheduled on a date
    is completed on that date.

    Dates with no scheduled habits are ignored.
    """

    from collections import defaultdict

    daily_scheduled = defaultdict(set)
    daily_completed = defaultdict(set)

    for habit_id, day in scheduled:
        daily_scheduled[day].add(habit_id)

    for habit_id, day in completed:
        daily_completed[day].add(habit_id)

    longest = 0
    current = 0

    for day in sorted(daily_scheduled):
        required = daily_scheduled[day]
        done = daily_completed.get(day, set())

        if required.issubset(done):
            current += 1
            longest = max(longest, current)
        else:
            current = 0

    return longest


def calculate_perfect_weeks(scheduled, completed):
    """
    Perfect Week: all scheduled challenge habit instances
    during the 7-day challenge period must be completed.

    Returns 1 if perfect, otherwise 0.
    """
    if not scheduled:
        return 0

    return int(set(scheduled).issubset(set(completed)))



def calculate_challenge_scores(challenge):
    """
    Calculate rankings for all participants.
    """

    data = get_challenge_data(challenge)

    results = []

    for user_id, stats in data.items():

        if challenge.challenge_type == Challenge.Type.MOST_COMPLETIONS:
            score = stats["completed"]

        elif challenge.challenge_type == Challenge.Type.HIGHEST_CONSISTENCY:
            score = (
                round(
                    stats["completed"] / stats["scheduled"] * 100,
                    2,
                )
                if stats["scheduled"]
                else 0
            )

        elif challenge.challenge_type == Challenge.Type.LONGEST_STREAK:
            score = stats["longest_streak"]

        elif challenge.challenge_type == Challenge.Type.FIRST_TO_TARGET:
            score = stats["completed"]

        elif challenge.challenge_type == Challenge.Type.PERFECT_WEEK:
            score = stats["perfect_weeks"]

        else:
            score = 0

        results.append({
            "user": stats["user"],
            "user_id": user_id,
            "score": score,
            "completed": stats["completed"],
            "scheduled": stats["scheduled"],
            "consistency": (
                round(
                    stats["completed"] / stats["scheduled"] * 100,
                    2,
                )
                if stats["scheduled"]
                else 0
            ),
            "longest_streak": stats["longest_streak"],
            "perfect_weeks": stats["perfect_weeks"],
            "target_reached": stats["target_reached"],
        })

    results.sort(
        key=lambda result: result["score"],
        reverse=True,
    )

    for index, result in enumerate(results, start=1):
        result["rank"] = index

    return results



def get_challenge_winner(challenge):
    """
    Return the winner.

    FIRST_TO_TARGET:
    - Counts only scheduled, completed challenge-habit instances.
    - Uses the exact completed_at timestamp.
    - Returns a list if multiple participants reach the target
      at the exact same timestamp.
    """

    results = calculate_challenge_scores(challenge)

    if not results:
        return None

    if challenge.challenge_type == Challenge.Type.FIRST_TO_TARGET:

        data = get_challenge_data(challenge)
        target = challenge.target
        reached = []

        for result in results:

            user_id = result["user_id"]

            if result["completed"] < target:
                continue

            valid_instances = data[user_id]["completed_instances"]

            logs = list(
                HabitLog.objects.filter(
                    user_id=user_id,
                    is_completed=True,
                    completed_at__isnull=False,
                    date__range=(
                        challenge.start_date,
                        challenge.end_date,
                    ),
                    habit__challenge_entries__challenge=challenge,
                )
                .distinct()
                .order_by("completed_at", "id")
            )

            valid_logs = [
                log for log in logs
                if (log.habit_id, log.date) in valid_instances
            ]

            if len(valid_logs) >= target:
                reached.append({
                    "timestamp": valid_logs[target - 1].completed_at,
                    "result": result,
                })

        if not reached:
            return None

        earliest = min(item["timestamp"] for item in reached)

        winners = [
            item["result"]
            for item in reached
            if item["timestamp"] == earliest
        ]

        return winners[0] if len(winners) == 1 else winners

    return results[0]
