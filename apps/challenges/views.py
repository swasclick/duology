
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect, get_object_or_404

from apps.relationships.models import SpaceMember

from .forms import ChallengeCreateForm
from .models import Challenge, ChallengeParticipant
from .selectors import (
    get_space_challenges,
    get_challenge,
    get_challenge_habits,
    get_challenge_participants,
    is_challenge_participant,
)
from .services import (
    create_challenge,
    sync_challenge_status,
    cancel_challenge,
)
from .scoring import (
    calculate_challenge_scores,
    get_challenge_winner,
)


def get_active_space(request):
    """Return the active Space if the user belongs to it."""

    space_id = request.session.get("active_space_id")

    if not space_id:
        return None

    membership = (
        SpaceMember.objects
        .select_related("space")
        .filter(
            space_id=space_id,
            user=request.user,
        )
        .first()
    )

    return membership.space if membership else None


@login_required
def challenge_list_view(request):

    space = get_active_space(request)

    if space is None:
        messages.error(request, "Select a Space first.")
        return redirect("space")

    challenges = get_space_challenges(space)

    for challenge in challenges:
        sync_challenge_status(challenge)

    return render(
        request,
        "challenges/challenge_list.html",
        {
            "space": space,
            "challenges": challenges,
        },
    )


@login_required
def challenge_create_view(request):

    space = get_active_space(request)

    if space is None:
        messages.error(request, "Select a Space first.")
        return redirect("space")

    if request.method == "POST":
        form = ChallengeCreateForm(
            request.POST,
            space=space,
        )

        if form.is_valid():
            try:
                challenge = create_challenge(
                    space=space,
                    created_by=request.user,
                    name=form.cleaned_data["name"],
                    description=form.cleaned_data["description"],
                    challenge_type=form.cleaned_data["challenge_type"],
                    start_date=form.cleaned_data["start_date"],
                    end_date=form.cleaned_data["end_date"],
                    target=form.cleaned_data["target"],
                    selected_habit_ids=form.cleaned_data["habits"].values_list(
                        "id",
                        flat=True,
                    ),
                )

                messages.success(
                    request,
                    "Challenge created successfully!",
                )

                return redirect(
                    "challenge_detail",
                    challenge_id=challenge.id,
                )

            except (ValidationError, ValueError, PermissionError) as error:
                if isinstance(error, ValidationError):
                    error_message = "; ".join(error.messages)
                else:
                    error_message = str(error)

                messages.error(request, error_message)

    else:
        form = ChallengeCreateForm(space=space)

    return render(
        request,
        "challenges/challenge_create.html",
        {
            "form": form,
            "space": space,
        },
    )


@login_required
def challenge_detail_view(request, challenge_id):

    space = get_active_space(request)

    if space is None:
        messages.error(request, "Select a Space first.")
        return redirect("space")

    challenge = get_object_or_404(
        Challenge.objects.select_related("space", "created_by"),
        id=challenge_id,
        space=space,
    )

    sync_challenge_status(challenge)

    participants = get_challenge_participants(challenge)
    habits = get_challenge_habits(challenge)

    is_participant = is_challenge_participant(
        challenge,
        request.user,
    )

    scores = []
    winner = None

    if challenge.status in (
        Challenge.Status.ACTIVE,
        Challenge.Status.COMPLETED,
    ):
        scores = calculate_challenge_scores(challenge)

    if challenge.status == Challenge.Status.COMPLETED:
        winner = get_challenge_winner(challenge)

    return render(
        request,
        "challenges/challenge_detail.html",
        {
            "space": space,
            "challenge": challenge,
            "participants": participants,
            "habits": habits,
            "scores": scores,
            "winner": winner,
            "is_participant": is_participant,
            "is_creator": challenge.created_by_id == request.user.id,
        },
    )


@login_required
def challenge_cancel_view(request, challenge_id):

    if request.method != "POST":
        return redirect("challenge_list")

    space = get_active_space(request)

    if space is None:
        messages.error(request, "Select a Space first.")
        return redirect("space")

    challenge = get_object_or_404(
        Challenge,
        id=challenge_id,
        space=space,
    )

    try:
        cancel_challenge(
            challenge,
            request.user,
        )

        messages.success(
            request,
            "Challenge cancelled.",
        )

    except (ValidationError, ValueError, PermissionError) as error:
        if isinstance(error, ValidationError):
            error_message = "; ".join(error.messages)
        else:
            error_message = str(error)

        messages.error(request, error_message)

    return redirect(
        "challenge_detail",
        challenge_id=challenge.id,
    )


def check_first_to_target_challenges(log):
    """
    Automatically complete active FIRST_TO_TARGET challenges
    when a participant reaches the target.

    Called whenever a habit is completed.
    """

    from .scoring import calculate_challenge_scores

    challenges = (
        Challenge.objects.filter(
            challenge_type=Challenge.Type.FIRST_TO_TARGET,
            status=Challenge.Status.ACTIVE,
            start_date__lte=log.date,
            end_date__gte=log.date,
            challenge_habits__habit=log.habit,
        )
        .distinct()
    )

    for challenge in challenges:

        # Lock the challenge before checking its status.
        challenge = (
            Challenge.objects
            .select_for_update()
            .get(pk=challenge.pk)
        )

        if challenge.status != Challenge.Status.ACTIVE:
            continue

        results = calculate_challenge_scores(challenge)

        target_reached = any(
            result["completed"] >= challenge.target
            for result in results
        )

        if target_reached:
            challenge.status = Challenge.Status.COMPLETED
            challenge.save(
                update_fields=["status", "updated_at"]
            )
