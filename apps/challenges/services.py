
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.relationships.models import SpaceMember
from apps.habits.models import Habit

from .models import (
    Challenge,
    ChallengeHabit,
    ChallengeParticipant,
)


# --------------------------------------------------
# CHALLENGE CREATION
# --------------------------------------------------

@transaction.atomic
def create_challenge(
    *,
    space,
    created_by,
    name,
    challenge_type,
    start_date,
    end_date,
    selected_habit_ids,
    description="",
    target=None,
):
    """
    Create a challenge, associate selected shared habits,
    and automatically enroll all current Space members.
    """

    # 1. Validate creator membership.

    is_member = SpaceMember.objects.filter(
        space=space,
        user=created_by
    ).exists()

    if not is_member:
        raise ValidationError(
            "You must belong to this Shared Space to create a challenge."
        )

    # 2. Validate selected habits.

    selected_habit_ids = list(set(selected_habit_ids))

    if not selected_habit_ids:
        raise ValidationError(
            "Select at least one habit for the challenge."
        )

    eligible_habits = Habit.objects.filter(
        id__in=selected_habit_ids,
        space=space,
        scope=Habit.Scope.SHARED,
        is_active=True
    )

    if eligible_habits.count() != len(selected_habit_ids):
        raise ValidationError(
            "One or more selected habits are invalid, inactive, "
            "or do not belong to this Shared Space."
        )

    # 3. Create challenge.

    challenge = Challenge(
        space=space,
        name=name.strip(),
        description=description.strip(),
        challenge_type=challenge_type,
        start_date=start_date,
        end_date=end_date,
        target=target,
        created_by=created_by,
    )

    challenge.full_clean()
    challenge.save()

    # 4. Associate selected habits.

    for habit in eligible_habits:
        challenge_habit = ChallengeHabit(
            challenge=challenge,
            habit=habit
        )

        challenge_habit.full_clean()
        challenge_habit.save()

    # 5. Enroll all current Space members.

    members = SpaceMember.objects.filter(
        space=space
    ).select_related("user")

    for membership in members:
        participant = ChallengeParticipant(
            challenge=challenge,
            user=membership.user
        )

        participant.full_clean()
        participant.save()

    return challenge


# --------------------------------------------------
# CHALLENGE LIFECYCLE
# --------------------------------------------------

@transaction.atomic
def sync_challenge_status(challenge):
    """
    Synchronize challenge status with its dates.

    Upcoming -> Active -> Completed

    Cancelled challenges remain cancelled.
    """

    if challenge.status in (
        Challenge.Status.COMPLETED,
        Challenge.Status.CANCELLED
    ):
        return challenge

    today = timezone.localdate()

    if today > challenge.end_date:
        new_status = Challenge.Status.COMPLETED

    elif today >= challenge.start_date:
        new_status = Challenge.Status.ACTIVE

    else:
        new_status = Challenge.Status.UPCOMING

    if challenge.status != new_status:
        challenge.status = new_status

        challenge.save(
            update_fields=["status", "updated_at"]
        )

    return challenge


@transaction.atomic
def start_challenge(challenge):
    """
    Start an upcoming challenge if its start date has arrived.
    """

    if challenge.status != Challenge.Status.UPCOMING:
        raise ValidationError(
            "Only upcoming challenges can be started."
        )

    today = timezone.localdate()

    if today < challenge.start_date:
        raise ValidationError(
            "This challenge has not reached its start date."
        )

    if today > challenge.end_date:
        challenge.status = Challenge.Status.COMPLETED

        challenge.save(
            update_fields=["status", "updated_at"]
        )

        return challenge

    challenge.status = Challenge.Status.ACTIVE

    challenge.save(
        update_fields=["status", "updated_at"]
    )

    return challenge


@transaction.atomic
def complete_challenge(challenge):
    """
    Complete a challenge after its end date.

    Final scoring and winner determination will be
    integrated when we implement the scoring engine.
    """

    if challenge.status == Challenge.Status.CANCELLED:
        raise ValidationError(
            "Cancelled challenges cannot be completed."
        )

    if challenge.status == Challenge.Status.COMPLETED:
        return challenge

    today = timezone.localdate()

    if today <= challenge.end_date:
        raise ValidationError(
            "The challenge period has not ended yet."
        )

    challenge.status = Challenge.Status.COMPLETED

    challenge.save(
        update_fields=["status", "updated_at"]
    )

    return challenge


@transaction.atomic
def cancel_challenge(challenge, user):
    """
    Allow the challenge creator to cancel an upcoming
    or active challenge.
    """

    if challenge.created_by_id != user.id:
        raise ValidationError(
            "Only the challenge creator can cancel it."
        )

    if challenge.status in (
        Challenge.Status.COMPLETED,
        Challenge.Status.CANCELLED
    ):
        raise ValidationError(
            "This challenge cannot be cancelled."
        )

    challenge.status = Challenge.Status.CANCELLED

    challenge.save(
        update_fields=["status", "updated_at"]
    )

    return challenge
from django.db import transaction
from django.utils import timezone


@transaction.atomic
def check_first_to_target_challenges(log):
    """
    Check whether a completion reaches the target of any
    active First to Target challenge containing this habit.
    """

    from .models import Challenge
    from .scoring import calculate_challenge_scores

    today = timezone.localdate()

    challenges = (
        Challenge.objects.filter(
            challenge_type=Challenge.Type.FIRST_TO_TARGET,
            status__in=[
                Challenge.Status.UPCOMING,
                Challenge.Status.ACTIVE,
            ],
            start_date__lte=log.date,
            end_date__gte=log.date,
            challenge_habits__habit=log.habit,
        )
        .distinct()
    )

    for challenge in challenges:
        challenge = Challenge.objects.select_for_update().get(
            pk=challenge.pk
        )

        if challenge.status in (
            Challenge.Status.COMPLETED,
            Challenge.Status.CANCELLED,
        ):
            continue

        if today < challenge.start_date or today > challenge.end_date:
            continue

        results = calculate_challenge_scores(challenge)

        target_reached = any(
            result["completed"] >= challenge.target
            for result in results
        )

        if target_reached:
            challenge.status = Challenge.Status.COMPLETED
            challenge.save(update_fields=["status", "updated_at"])
        elif challenge.status == Challenge.Status.UPCOMING:
            challenge.status = Challenge.Status.ACTIVE
            challenge.save(update_fields=["status", "updated_at"])