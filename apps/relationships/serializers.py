
from rest_framework import serializers

from .models import Space, SpaceMember


class CreateSpaceSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=100,
        required=False,
        default="Our Space"
    )


class SpaceMemberSerializer(serializers.ModelSerializer):

    username = serializers.CharField(
        source="user.username",
        read_only=True
    )

    display_name = serializers.CharField(
        source="user.display_name",
        read_only=True
    )

    class Meta:
        model = SpaceMember
        fields = [
            "id",
            "username",
            "display_name",
            "role",
            "joined_at",
        ]


class SpaceSerializer(serializers.ModelSerializer):

    members = SpaceMemberSerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Space
        fields = [
            "id",
            "name",
            "created_by",
            "created_at",
            "members",
        ]
