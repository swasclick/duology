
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

    # Find the schedule version currently in effect.
    current_version = (
        HabitScheduleVersion.objects
        .filter(
            habit=habit,
            effective_from__lte=today,
        )
        .order_by("-effective_from")
        .first()
    )

    current_weekdays = (
        list(
            current_version.days.values_list(
                "weekday",
                flat=True,
            )
        )
        if current_version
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
        "weekdays": current_weekdays,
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
