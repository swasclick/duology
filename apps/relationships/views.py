
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.shortcuts import get_object_or_404
from .forms import SpaceCreationForm, SpaceEditForm
from .services import rename_space
from apps.relationships.forms import SpaceCreationForm
from apps.relationships.models import SpaceMember
from apps.relationships.services import create_space, create_invitation
from django.utils.http import url_has_allowed_host_and_scheme


@login_required

@login_required
def space_view(request):
    memberships = (
        SpaceMember.objects
        .filter(user=request.user)
        .select_related("space")
        .order_by("space__name")
    )

    if request.method == "POST":
        form = SpaceCreationForm(request.POST)

        if form.is_valid():
            create_space(
                request.user,
                name=form.cleaned_data["name"],
            )

            messages.success(request, "Space created!")
            return redirect("space")

    else:
        form = SpaceCreationForm()

    return render(request, "relationships/space.html", {
        "form": form,
        "memberships": memberships,
    })


@login_required
def edit_space_view(request, space_id):
    membership = get_object_or_404(
        SpaceMember.objects.select_related("space"),
        space_id=space_id,
        user=request.user,
        role=SpaceMember.Role.OWNER,
    )

    space = membership.space

    if request.method == "POST":
        form = SpaceEditForm(request.POST)

        if form.is_valid():
            try:
                rename_space(
                    space.id,
                    request.user,
                    form.cleaned_data["name"],
                )
                messages.success(request, "Space renamed successfully.")
                return redirect("space")

            except PermissionError as error:
                messages.error(request, str(error))
    else:
        form = SpaceEditForm(initial={"name": space.name})

    return render(request, "relationships/edit_space.html", {
        "form": form,
        "space": space,
    })


@login_required
def invite_member_view(request, space_id):
    if request.method != "POST":
        return redirect("space")

    try:
        invitation = create_invitation(
            space_id=space_id,
            user=request.user,
        )

        invitation_url = reverse(
            "accept_invitation",
            kwargs={"token": invitation.token},
        )

        request.session["invitation_link"] = request.build_absolute_uri(
            invitation_url
        )

        messages.success(request, "Invitation created!")

    except ValueError as error:
        messages.error(request, str(error))

    return redirect("space")


from django.shortcuts import get_object_or_404
from django.urls import reverse

from apps.relationships.models import SpaceInvitation
from apps.relationships.services import accept_invitation


@login_required
def accept_invitation_view(request, token):
    invitation = get_object_or_404(
        SpaceInvitation.objects.select_related("space"),
        token=token,
    )

    if request.method == "POST":
        try:
            accept_invitation(token, request.user)

            request.session.pop("invitation_link", None)

            messages.success(
                request,
                f"You joined {invitation.space.name}!"
            )

            return redirect("space")

        except ValueError as error:
            messages.error(request, str(error))
            return redirect("space")

    return render(
        request,
        "relationships/accept_invitation.html",
        {"invitation": invitation},
    )


from django.utils.http import url_has_allowed_host_and_scheme


@login_required
def select_space_view(request):
    if request.method != "POST":
        return redirect("dashboard")

    space_id = request.POST.get("space_id")

    is_member = SpaceMember.objects.filter(
        user=request.user,
        space_id=space_id,
    ).exists()

    if is_member:
        request.session["active_space_id"] = int(space_id)
    else:
        messages.error(request, "You are not a member of that Space.")

    next_url = request.POST.get("next")

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)

    return redirect("dashboard")


@login_required
def select_space_view(request):
    if request.method != "POST":
        return redirect("dashboard")

    space_id = request.POST.get("space_id")

    is_member = SpaceMember.objects.filter(
        user=request.user,
        space_id=space_id,
    ).exists()

    if is_member:
        request.session["active_space_id"] = int(space_id)
    else:
        messages.error(request, "You are not a member of that Space.")

    next_url = request.POST.get("next")

    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)

    return redirect("dashboard")
