
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect

from apps.relationships.forms import SpaceCreationForm
from apps.relationships.models import SpaceMember
from apps.relationships.services import create_space, create_invitation


@login_required
def space_view(request):
    memberships = SpaceMember.objects.filter(
        user=request.user
    ).select_related("space")

    if request.method == "POST":
        form = SpaceCreationForm(request.POST)

        if form.is_valid():
            if memberships.exists():
                messages.error(
                    request,
                    "You already belong to a Space."
                )
            else:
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
