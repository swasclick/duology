from django.shortcuts import redirect
from django.contrib.auth.decorators import login_required


def home_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    return redirect("login")