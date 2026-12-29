
from django.contrib import admin
from .models import XPTransaction


@admin.register(XPTransaction)
class XPTransactionAdmin(admin.ModelAdmin):

    list_display = (
        "user",
        "transaction_type",
        "source",
        "amount",
        "habit_log",
        "created_at"
    )

    list_filter = (
        "transaction_type",
        "source",
        "created_at"
    )

    search_fields = (
        "user__username",
        "description"
    )

    readonly_fields = ("created_at",)
