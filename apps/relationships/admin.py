from django.contrib import admin
from .models import Space, SpaceMember, SpaceInvitation


@admin.register(Space)
class SpaceAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_by", "created_at")
    search_fields = ("name",)


@admin.register(SpaceMember)
class SpaceMemberAdmin(admin.ModelAdmin):
    list_display = ("user", "space", "role", "joined_at")
    list_filter = ("role",)
    search_fields = ("user__username", "space__name")
    

@admin.register(SpaceInvitation)
class SpaceInvitationAdmin(admin.ModelAdmin):

    list_display = (
        "space",
        "created_by",
        "accepted_by",
        "created_at",
        "expires_at",
        "accepted_at"
    )

    readonly_fields = (
        "token",
        "created_at",
        "accepted_at"
    )

    list_filter = ("created_at", "expires_at")
    search_fields = (
        "space__name",
        "created_by__username",
        "accepted_by__username"
    )
