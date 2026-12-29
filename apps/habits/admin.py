
from django.contrib import admin
from .models import Habit, HabitSchedule, HabitLog


class HabitScheduleInline(admin.TabularInline):
    model = HabitSchedule
    extra = 1


@admin.register(Habit)
class HabitAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "scope",
        "created_by",
        "owner",
        "space",
        "is_active",
        "created_at"
    )

    list_filter = ("scope", "is_active")
    search_fields = ("name", "description")
    inlines = [HabitScheduleInline]


@admin.register(HabitSchedule)
class HabitScheduleAdmin(admin.ModelAdmin):
    list_display = ("habit", "weekday")
    list_filter = ("weekday",)

@admin.register(HabitLog)
class HabitLogAdmin(admin.ModelAdmin):
    list_display = (
        "habit",
        "user",
        "date",
        "is_completed",
        "completed_at"
    )

    list_filter = ("is_completed", "date")
    search_fields = ("habit__name", "user__username")