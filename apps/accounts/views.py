from django.db.models import Q
from apps.habits.models import Habit
from django.shortcuts import render, redirect
from django.contrib.auth import login
from .forms import RegistrationForm
from django.contrib.auth.decorators import login_required
from apps.analytics.services import get_dashboard_data
from apps.analytics.services import get_weekly_analytics
from apps.relationships.context_processors import get_active_space_for_request
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from apps.analytics.services import (
    get_dashboard_data,
    get_weekly_analytics,
)
from apps.relationships.context_processors import get_active_space_for_request
from apps.relationships.models import Space, SpaceMember
from apps.relationships.models import SpaceMember
def register_view(request):

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":

        form = RegistrationForm(request.POST)

        if form.is_valid():

            user = form.save()

            # Automatically log in the newly registered user.
            login(request, user)

            return redirect("dashboard")

    else:
        form = RegistrationForm()

    return render(
        request,
        "accounts/register.html",
        {"form": form}
    )




@login_required
def dashboard_view(request):
    active_space = get_active_space_for_request(request)

    context = get_dashboard_data(
        request.user,
        active_space=active_space,
    )

    weekly_data = get_weekly_analytics(
        request.user,
        active_space=active_space,
    )

    context.update(weekly_data)

    context["active_space"] = active_space
    context["read_only"] = False

    # Members who can be viewed from this Space.
    context["space_members"] = []

    if active_space:
        context["space_members"] = list(
            SpaceMember.objects
            .filter(space=active_space)
            .exclude(user=request.user)
            .select_related("user")
        )
    # Archived habits visible in the current dashboard.
    archived_filters = Q(
        owner=request.user,
        scope=Habit.Scope.PERSONAL,
    )

    if active_space:
        archived_filters |= Q(
            space=active_space,
            scope=Habit.Scope.SHARED,
        )

    context["archived_habits"] = (
        Habit.objects
        .filter(archived_filters, is_active=False)
        .order_by("-updated_at")
    )
    return render(
        request,
        "dashboard/index.html",
        context,
    )


@login_required
def partner_dashboard_view(request, space_id, member_id):

    # Verify that the requested Space exists.
    space = get_object_or_404(Space, pk=space_id)

    # Verify that the requesting user belongs to this Space.
    if not SpaceMember.objects.filter(
        space=space,
        user=request.user,
    ).exists():
        return redirect("dashboard")

    # Verify that the target member belongs to this Space.
    target_membership = get_object_or_404(
        SpaceMember.objects.select_related("user"),
        space=space,
        user_id=member_id,
    )

    target_member = target_membership.user

    # Prevent viewing your own partner dashboard.
    if target_member == request.user:
        return redirect("dashboard")

    # Calculate the target member's progress.
    context = get_dashboard_data(
        target_member,
        active_space=space,
    )

    weekly_data = get_weekly_analytics(
        target_member,
        active_space=space,
    )

    context.update(weekly_data)

    context.update({
        "partner": target_member,
        "active_space": space,
        "read_only": True,
    })

    return render(
        request,
        "dashboard/index.html",
        context,
    )



@login_required
def partner_dashboard_view(request, space_id, member_id):
    active_space = get_active_space_for_request(request)

    if active_space is None:
        messages.error(request, "Select a Space first.")
        return redirect("dashboard")

    # Verify that the requesting user belongs to this Space.
    if not SpaceMember.objects.filter(
        space=active_space,
        user=request.user,
    ).exists():
        return redirect("dashboard")

    # Find the target member within this same Space.
    target_membership = get_object_or_404(
        SpaceMember.objects.select_related("user"),
        space=active_space,
        user_id=member_id,
    )

    target_member = target_membership.user

    # A member cannot open their own partner dashboard.
    if target_member == request.user:
        return redirect("dashboard")

    # Calculate analytics for the target member.
    context = get_dashboard_data(
        target_member,
        active_space=active_space,
    )

    weekly_data = get_weekly_analytics(
        target_member,
        active_space=active_space,
    )

    context.update(weekly_data)

    context.update({
        "partner": target_member,
        "active_space": active_space,
        "read_only": True,
    })

    return render(
        request,
        "dashboard/index.html",
        context,
    )
