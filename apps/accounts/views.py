
from django.shortcuts import render, redirect
from django.contrib.auth import login
from .forms import RegistrationForm
from django.contrib.auth.decorators import login_required
from apps.analytics.services import get_dashboard_data
from apps.analytics.services import get_weekly_analytics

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
    from apps.analytics.services import (
        get_dashboard_data,
        get_weekly_analytics,
    )

    context = get_dashboard_data(request.user)

    weekly_data = get_weekly_analytics(request.user)

    context.update(weekly_data)

    return render(
        request,
        "dashboard/index.html",
        context,
    )