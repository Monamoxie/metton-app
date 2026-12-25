from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_sync.exceptions import GoogleNotConfiguredError, GoogleOAuthError, InvalidOAuthStateError
from calendar_sync.services import GoogleOAuthService
from core.message_bag import MessageBag


class GoogleCallbackSerializer(serializers.Serializer):
    code = serializers.CharField()
    state = serializers.CharField()


class GoogleCallbackView(APIView):
    """POST /api/v1/calendar-sync/google/callback/ {code, state} -> finish connecting after Google sends the person back."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = GoogleCallbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            connection = GoogleOAuthService.connect(
                request.user, serializer.validated_data["code"], serializer.validated_data["state"]
            )
        except GoogleNotConfiguredError:
            return Response(
                {"_message": MessageBag.GOOGLE_CALENDAR_NOT_CONFIGURED},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except InvalidOAuthStateError:
            return Response(
                {"_message": MessageBag.DATA_IS_INVALID.format(data="state")},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except GoogleOAuthError:
            return Response(
                {"_message": MessageBag.GOOGLE_CALENDAR_CONNECT_FAILED},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        return Response(
            {
                "_message": MessageBag.GOOGLE_CALENDAR_CONNECTED,
                "connected": True,
                "account_email": connection.account_email,
            }
        )
