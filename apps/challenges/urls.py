
from django.urls import path

from . import views

urlpatterns = [
    path(
        "",
        views.challenge_list_view,
        name="challenge_list",
    ),
    path(
        "create/",
        views.challenge_create_view,
        name="challenge_create",
    ),
    path(
        "<int:challenge_id>/",
        views.challenge_detail_view,
        name="challenge_detail",
    ),
    path(
        "<int:challenge_id>/cancel/",
        views.challenge_cancel_view,
        name="challenge_cancel",
    ),
]
