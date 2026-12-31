
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.habits.forms import HabitCreationForm, HabitEditForm
from apps.habits.models import Habit, HabitScheduleVersion
from apps.habits.services import (
    _get_authorized_habit,
    archive_habit,
    complete_habit,
    create_initial_schedule,
    undo_habit_completion,
    update_habit,
)
from datetime import datetime

from django.contrib.auth import get_user_model
from django.http import JsonResponse

from apps.relationships.models import SpaceMember
from apps.habits.services import get_habit_stats

@login_required
def create_habit_view(request):
    form = HabitCreationForm(
        request.POST or None,
        user=request.user,
    )

    if request.method == "POST" and form.is_valid():
        scope = form.cleaned_data["scope"]
        space = form.cleaned_data["space"] if scope == "SHARED" else None
        owner = request.user if scope == "PERSONAL" else None

        try:
            with transaction.atomic():
                habit = Habit.objects.create(
                    name=form.cleaned_data["name"],
                    description=form.cleaned_data["description"],
                    scope=scope,
                    created_by=request.user,
                    owner=owner,
                    space=space,
                )

                create_initial_schedule(
                    habit=habit,
                    user=request.user,
                    weekdays=form.cleaned_data["weekdays"],
                )

            messages.success(request, "Habit created successfully!")
            return redirect("dashboard")

        except (ValueError, PermissionError) as error:
            messages.error(request, str(error))

    return render(
        request,
        "habits/create.html",
        {"form": form},
    )


@login_required
def habit_completion_view(request, habit_id):
    if request.method != "POST":
        return redirect("dashboard")

    action = request.POST.get("action")
    today = timezone.localdate()

    try:
        if action == "complete":
            complete_habit(
                habit_id=habit_id,
                user=request.user,
                date=today,
                xp_amount=10,
            )
            messages.success(request, "Habit completed! +10 XP")

        elif action == "undo":
            undo_habit_completion(
                habit_id=habit_id,
                user=request.user,
                date=today,
            )
            messages.info(request, "Completion undone.")

        else:
            messages.error(request, "Invalid action.")

    except (ObjectDoesNotExist, PermissionError, ValueError) as error:
        messages.error(request, str(error))

    return redirect("dashboard")


@login_required

def edit_habit_view(request, habit_id):
    habit = get_object_or_404(
        Habit,
        id=habit_id,
        is_active=True,
    )

    # Check whether the current user can edit this habit.
    try:
        with transaction.atomic():
            _get_authorized_habit(habit_id, request.user)

    except (ValueError, PermissionError) as error:
        messages.error(request, str(error))
        return redirect("dashboard")

    today = timezone.localdate()

    # Get the latest schedule version, including pending future versions.
    latest_version = (
        HabitScheduleVersion.objects
        .filter(habit=habit)
        .order_by("-effective_from")
        .first()
    )

    latest_weekdays = (
        list(
            latest_version.days.values_list(
                "weekday",
                flat=True,
            )
        )
        if latest_version
        else []
    )

    form = HabitEditForm(
        request.POST or None,
        user=request.user,
        habit=habit,
        initial={
            "name": habit.name,
            "description": habit.description,
            "scope": habit.scope,
            "space": habit.space_id,
            "weekdays": latest_weekdays,
        },
    )

    if request.method == "POST" and form.is_valid():
        try:
            update_habit(
                habit_id=habit_id,
                user=request.user,
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                weekdays=form.cleaned_data["weekdays"],
                scope=form.cleaned_data["scope"],
                space=form.cleaned_data["space"],
            )

            messages.success(request, "Habit updated successfully!")
            return redirect("dashboard")

        except (ValueError, PermissionError) as error:
            messages.error(request, str(error))

    return render(
        request,
        "habits/edit.html",
        {
            "form": form,
            "habit": habit,
        },
    )

@login_required
def delete_habit_view(request, habit_id):
    if request.method != "POST":
        return redirect("dashboard")

    try:
        archive_habit(habit_id, request.user)
        messages.success(request, "Habit archived successfully!")

    except (ValueError, PermissionError) as error:
        messages.error(request, str(error))

    return redirect("dashboard")

@login_required
def habit_stats_view(request, habit_id):
    habit = get_object_or_404(
        Habit,
        pk=habit_id,
        is_active=True,
    )

    # Authorize the requesting user.
    try:
        with transaction.atomic():
            _get_authorized_habit(habit_id, request.user)

    except (PermissionError, ValueError):
        return JsonResponse(
            {"error": "You cannot access this habit."},
            status=403,
        )

    # Determine whose statistics are requested.
    target_user_id = request.GET.get("user_id")

    if target_user_id:
        try:
            target_user_id = int(target_user_id)
        except (TypeError, ValueError):
            return JsonResponse(
                {"error": "Invalid user ID."},
                status=400,
            )

        target_user = get_user_model().objects.filter(
            pk=target_user_id
        ).first()
    else:
        target_user = request.user

    if target_user is None:
        return JsonResponse(
            {"error": "User not found."},
            status=404,
        )

    # Personal habits: only the owner can view their own stats.
    if habit.scope == Habit.Scope.PERSONAL:
        if (
            habit.owner_id != request.user.id
            or target_user.id != request.user.id
        ):
            return JsonResponse(
                {"error": "You cannot access these statistics."},
                status=403,
            )

        members = [{
            "id": request.user.id,
            "name": request.user.get_short_name()
                    or request.user.username,
        }]

    # Shared habits: either Space member can inspect either member.
    else:
        memberships = list(
            SpaceMember.objects
            .filter(space=habit.space)
            .select_related("user")
        )

        member_ids = {
            membership.user_id
            for membership in memberships
        }

        if target_user.id not in member_ids:
            return JsonResponse(
                {"error": "This user is not a member of the Space."},
                status=403,
            )

        members = [
            {
                "id": membership.user_id,
                "name": (
                    membership.user.get_short_name()
                    or membership.user.username
                ),
            }
            for membership in memberships
        ]

    # Determine the requested calendar month.
    month_param = request.GET.get("month")

    try:
        if month_param:
            month_start = datetime.strptime(
                month_param,
                "%Y-%m",
            ).date().replace(day=1)
        else:
            month_start = timezone.localdate().replace(day=1)

    except ValueError:
        return JsonResponse(
            {"error": "Invalid month. Use YYYY-MM."},
            status=400,
        )

    stats = get_habit_stats(
        habit=habit,
        target_user=target_user,
        month_start=month_start,
    )

    return JsonResponse({
        "habit": {
            "id": habit.id,
            "name": habit.name,
        },
        "target_user": {
            "id": target_user.id,
            "name": (
                target_user.get_short_name()
                or target_user.username
            ),
        },
        "members": members,
        **stats,
    })

