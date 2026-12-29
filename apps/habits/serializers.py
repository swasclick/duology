
from rest_framework import serializers

from .models import HabitLog


class CompleteHabitSerializer(serializers.Serializer):
    date = serializers.DateField(required=False)


class UndoHabitSerializer(serializers.Serializer):
    date = serializers.DateField()


class HabitLogSerializer(serializers.ModelSerializer):

    class Meta:
        model = HabitLog
        fields = [
            "id",
            "habit",
            "user",
            "date",
            "is_completed",
            "completed_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = fields
