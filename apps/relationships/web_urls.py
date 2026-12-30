
from django.urls import path
from apps.relationships import views

urlpatterns = [
    path("", views.space_view, name="space"),

    path(
        "select/",
        views.select_space_view,
        name="select_space",
    ),

    path(
        "<int:space_id>/edit/",
        views.edit_space_view,
        name="edit_space",
    ),

    path(
        "<int:space_id>/invite/",
        views.invite_member_view,
        name="invite_member",
    ),

    path(
        "invitations/<uuid:token>/accept/",
        views.accept_invitation_view,
        name="accept_invitation",
    ),
]
