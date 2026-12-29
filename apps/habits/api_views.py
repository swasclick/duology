
from django.core.exceptions import ObjectDoesNotExist

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from .serializers import (
    CompleteHabitSerializer,
    UndoHabitSerializer,
    HabitLogSerializer
)

from .services import (
    complete_habit,
    undo_habit_completion
)


class CompleteHabitView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, habit_id):

        serializer = CompleteHabitSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            log = complete_habit(
                habit_id=habit_id,
                user=request.user,
                date=serializer.validated_data.get("date")
            )

        except ObjectDoesNotExist:
            return Response(
                {"error": "Habit not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        except PermissionError as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_403_FORBIDDEN
            )

        except ValueError as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            HabitLogSerializer(log).data,
            status=status.HTTP_200_OK
        )


class UndoHabitView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, habit_id):

        serializer = UndoHabitSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            log = undo_habit_completion(
                habit_id=habit_id,
                user=request.user,
                date=serializer.validated_data["date"]
            )

        except ObjectDoesNotExist:
            return Response(
                {"error": "Habit not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        except PermissionError as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_403_FORBIDDEN
            )

        except ValueError as error:
            return Response(
                {"error": str(error)},
                status=status.HTTP_400_BAD_REQUEST
            )

        return Response(
            HabitLogSerializer(log).data,
            status=status.HTTP_200_OK
        )
