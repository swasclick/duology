
from django.urls import path

from .api_views import (
    CompleteHabitView,
    UndoHabitView
)

urlpatterns = [
    path(
        "<int:habit_id>/complete/",
        CompleteHabitView.as_view(),
        name="complete-habit"
    ),

    path(
        "<int:habit_id>/undo/",
        UndoHabitView.as_view(),
        name="undo-habit"
    ),
]
