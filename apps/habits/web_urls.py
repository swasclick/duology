from django.urls import path
from .views import (
    create_habit_view,
    habit_completion_view,
    edit_habit_view,
    delete_habit_view,
    habit_stats_view,
)

urlpatterns = [
    path("create/", create_habit_view, name="create-habit"),
    path(
        "<int:habit_id>/completion/",
        habit_completion_view,
        name="habit-completion",
    ),
    path(
    "<int:habit_id>/edit/",
    edit_habit_view,
    name="edit_habit",
),
path(
    "<int:habit_id>/delete/",
    delete_habit_view,
    name="delete_habit",
),
path(
    "<int:habit_id>/stats/",
    habit_stats_view,
    name="habit-stats",
),
]

