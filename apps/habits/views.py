
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, redirect
from django.utils import timezone
from apps.habits.models import HabitScheduleVersion
from apps.habits.forms import HabitCreationForm
from apps.habits.models import Habit, HabitSchedule
from apps.relationships.models import SpaceMember
from django.shortcuts import get_object_or_404

from apps.habits.forms import HabitEditForm
from apps.habits.models import Habit
from apps.habits.services import update_habit, archive_habit, create_initial_schedule

@login_required
def create_habit_view(request):
    if request.method == "POST":
        form = HabitCreationForm(request.POST)

        if form.is_valid():
            scope = form.cleaned_data["scope"]

            scope = form.cleaned_data["scope"]
            space = form.cleaned_data["space"] if scope == "SHARED" else None
            owner = request.user if scope == "PERSONAL" else None
            return redirect("create_habit")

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
                    weekdays=form.cleaned_data["weekdays"]
                )

            messages.success(
                request,
                "Habit created successfully!"
            )
            return redirect("dashboard")

    else:
        form = HabitCreationForm()

    return render(
        request,
        "habits/create.html",
        {"form": form},
    )

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ObjectDoesNotExist
from django.shortcuts import redirect
from django.utils import timezone

from .services import complete_habit, undo_habit_completion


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

@login_required
def edit_habit_view(request, habit_id):

    habit = get_object_or_404(
        Habit,
        id=habit_id,
        is_active=True,
    )

    # Verify authorization.
    from django.db import transaction
    from apps.habits.services import _get_authorized_habit

    try:
        with transaction.atomic():
            _get_authorized_habit(habit_id, request.user)

    except (ValueError, PermissionError) as error:
        messages.error(request, str(error))
        return redirect("dashboard")

    today = timezone.localdate()

    # Get the schedule version currently applicable.
    current_version = (
        HabitScheduleVersion.objects
        .filter(
            habit=habit,
            effective_from__lte=today
        )
        .order_by("-effective_from")
        .first()
    )

    current_weekdays = (
        list(
            current_version.days.values_list(
                "weekday",
                flat=True
            )
        )
        if current_version else []
    )

    if request.method == "POST":
        form = HabitEditForm(request.POST)

        if form.is_valid():
            update_habit(
                habit_id=habit_id,
                user=request.user,
                name=form.cleaned_data["name"],
                description=form.cleaned_data["description"],
                weekdays=form.cleaned_data["weekdays"],
            )

            messages.success(
                request,
                "Habit updated successfully!"
            )
            return redirect("dashboard")

    else:
        form = HabitEditForm(initial={
            "name": habit.name,
            "description": habit.description,
            "weekdays": current_weekdays,
        })

    return render(request, "habits/edit.html", {
        "form": form,
        "habit": habit,
    })


@login_required
def delete_habit_view(request, habit_id):
    if request.method != "POST":
        return redirect("dashboard")

    try:
        archive_habit(habit_id, request.user)
        messages.success(request, "Habit archived successfully!")

    except ValueError as error:
        messages.error(request, str(error))

    return redirect("dashboard")
