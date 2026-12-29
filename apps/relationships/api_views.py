
from django.core.exceptions import ObjectDoesNotExist

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from rest_framework.reverse import reverse

from .serializers import (
    CreateSpaceSerializer,
    SpaceSerializer,
    SpaceMemberSerializer,
)

from .services import (
    create_space,
    create_invitation,
    accept_invitation,
)


class CreateSpaceView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request):

        serializer = CreateSpaceSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        space = create_space(
            user=request.user,
            name=serializer.validated_data["name"]
        )

        return Response(
            SpaceSerializer(space).data,
            status=status.HTTP_201_CREATED
        )


class CreateInvitationView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, space_id):

        try:
            invitation = create_invitation(
                space_id=space_id,
                user=request.user
            )

        except ObjectDoesNotExist:
            return Response(
                {"error": "Space not found."},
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

        accept_endpoint = reverse(
            "accept-space-invitation",
            kwargs={"token": invitation.token},
            request=request
        )

        return Response(
            {
                "token": str(invitation.token),
                "accept_endpoint": accept_endpoint,
                "expires_at": invitation.expires_at,
            },
            status=status.HTTP_201_CREATED
        )


class AcceptInvitationView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, token):

        try:
            membership = accept_invitation(
                token=token,
                user=request.user
            )

        except ObjectDoesNotExist:
            return Response(
                {"error": "Invitation not found."},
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
            SpaceMemberSerializer(membership).data,
            status=status.HTTP_200_OK
        )
