from django.db import transaction
from django.db.models import (
    Sum, Case, When, F, IntegerField, Value
)
from django.db.models.functions import Coalesce

from apps.habits.models import HabitLog
from apps.relationships.models import SpaceMember
from .models import XPTransaction


def get_xp_balance(user):
    """
    Calculate the user's current XP balance
    from their transaction history.
    """

    result = XPTransaction.objects.filter(
        user=user
    ).aggregate(
        balance=Coalesce(
            Sum(
                Case(
                    When(
                        transaction_type="EARN",
                        then=F("amount")
                    ),
                    When(
                        transaction_type="SPEND",
                        then=-F("amount")
                    ),
                    output_field=IntegerField()
                )
            ),
            Value(0)
        )
    )

    return result["balance"]


def award_habit_xp(habit_log, amount=10):
    if amount <= 0:
        raise ValueError("XP amount must be positive.")

    with transaction.atomic():
        locked_log = (
            HabitLog.objects
            .select_for_update()
            .select_related("habit", "user")
            .get(pk=habit_log.pk)
        )

        if not locked_log.is_completed:
            raise ValueError("Cannot award XP for an incomplete habit.")

        habit = locked_log.habit

        if habit.scope == "PERSONAL":
            authorized = habit.owner_id == locked_log.user_id
        else:
            from apps.relationships.models import SpaceMember

            authorized = SpaceMember.objects.filter(
                space_id=habit.space_id,
                user_id=locked_log.user_id,
            ).exists()

        if not authorized:
            raise PermissionError("User is not authorized for this habit.")

        latest = XPTransaction.objects.filter(
            habit_log=locked_log
        ).order_by("-created_at", "-id").first()

        if latest and latest.transaction_type == "EARN":
            return latest

        return XPTransaction.objects.create(
            user=locked_log.user,
            transaction_type="EARN",
            source="HABIT_COMPLETION",
            amount=amount,
            description=f"Completed habit: {habit.name}",
            habit_log=locked_log,
        )


def revoke_habit_xp(habit_log):
    with transaction.atomic():
        locked_log = (
            HabitLog.objects
            .select_for_update()
            .select_related("habit", "user")
            .get(pk=habit_log.pk)
        )

        latest = XPTransaction.objects.filter(
            habit_log=locked_log
        ).order_by("-created_at", "-id").first()

        if not latest or latest.transaction_type == "SPEND":
            return None

        return XPTransaction.objects.create(
            user=locked_log.user,
            transaction_type="SPEND",
            source="HABIT_COMPLETION",
            amount=latest.amount,
            description=f"Reversed XP for: {locked_log.habit.name}",
            habit_log=locked_log,
        )


def get_level_stats(user):
    xp = get_xp_balance(user)

    # Level 1 starts at 0 XP.
    level = (xp // 100) + 1

    xp_in_level = xp % 100
    xp_for_next_level = 100

    progress = (xp_in_level / xp_for_next_level) * 100
    
    return {
        "level": level,
        "xp_in_level": xp_in_level,
        "xp_for_next_level": xp_for_next_level,
        "level_progress": progress,
        "xp_remaining": xp_for_next_level - xp_in_level,
    }
