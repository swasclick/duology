
from django.urls import path

from .api_views import (
    CreateSpaceView,
    CreateInvitationView,
    AcceptInvitationView,
)

urlpatterns = [
    path(
        "",
        CreateSpaceView.as_view(),
        name="create-space"
    ),

    path(
        "<int:space_id>/invite/",
        CreateInvitationView.as_view(),
        name="create-space-invitation"
    ),

    path(
        "invitations/<uuid:token>/accept/",
        AcceptInvitationView.as_view(),
        name="accept-space-invitation"
    ),
]
