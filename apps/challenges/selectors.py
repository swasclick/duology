
from apps.habits.models import Habit, HabitLog

from .models import (
    Challenge,
    ChallengeHabit,
    ChallengeParticipant,
)


# --------------------------------------------------
# CHALLENGE QUERIES
# --------------------------------------------------

def get_challenge(challenge_id):
    """
    Retrieve a challenge with its related Space and creator.
    """

    return (
        Challenge.objects
        .select_related("space", "created_by")
        .filter(id=challenge_id)
        .first()
    )


def get_space_challenges(space, status=None):
    """
    Retrieve challenges belonging to a Shared Space.
    Optionally filter by status.
    """

    queryset = (
        Challenge.objects
        .filter(space=space)
        .select_related("space", "created_by")
        .prefetch_related(
            "challenge_habits__habit",
            "participants__user"
        )
    )

    if status:
        queryset = queryset.filter(status=status)

    return queryset


# --------------------------------------------------
# HABIT QUERIES
# --------------------------------------------------

def get_eligible_habits(space):
    """
    Retrieve active shared habits belonging to a Space.
    These are the habits available for challenge creation.
    """

    return (
        Habit.objects
        .filter(
            space=space,
            scope=Habit.Scope.SHARED,
            is_active=True
        )
        .order_by("name")
    )


def get_challenge_habits(challenge):
    """
    Retrieve habits selected for a challenge.
    """

    return (
        ChallengeHabit.objects
        .filter(challenge=challenge)
        .select_related("habit")
    )


# --------------------------------------------------
# PARTICIPANT QUERIES
# --------------------------------------------------

def get_challenge_participants(challenge):
    """
    Retrieve all participants in a challenge.
    """

    return (
        ChallengeParticipant.objects
        .filter(challenge=challenge)
        .select_related("user")
        .order_by("joined_at")
    )


def is_challenge_participant(challenge, user):
    """
    Check whether a user participates in a challenge.
    """

    return ChallengeParticipant.objects.filter(
        challenge=challenge,
        user=user
    ).exists()


# --------------------------------------------------
# HABIT LOG QUERIES
# --------------------------------------------------

def get_challenge_logs(challenge):
    """
    Retrieve habit logs for selected challenge habits
    and registered participants within the challenge period.

    Includes both completed and incomplete log records.
    """

    selected_habits = ChallengeHabit.objects.filter(
        challenge=challenge
    ).values("habit_id")

    participants = ChallengeParticipant.objects.filter(
        challenge=challenge
    ).values("user_id")

    return (
        HabitLog.objects
        .filter(
            habit_id__in=selected_habits,
            user_id__in=participants,
            date__range=(
                challenge.start_date,
                challenge.end_date
            )
        )
        .select_related("habit", "user")
        .order_by("date")
    )


def get_completed_challenge_logs(challenge):
    """
    Retrieve only completed habit logs.
    """

    return get_challenge_logs(challenge).filter(
        is_completed=True
    )
