from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_sync.services import GoogleOAuthService
from core.message_bag import MessageBag


class GoogleConnectionView(APIView):
    """
    GET    /api/v1/calendar-sync/google/ -> is Google Calendar connected, and as which account.
    DELETE /api/v1/calendar-sync/google/ -> disconnect it.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        connection = GoogleOAuthService.get_connection(request.user)
        return Response(
            {
                "connected": connection is not None,
                "account_email": connection.account_email if connection else None,
                "connected_at": connection.connected_at if connection else None,
            }
        )

    def delete(self, request):
        if not GoogleOAuthService.disconnect(request.user):
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Google Calendar connection")},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response({"_message": MessageBag.GOOGLE_CALENDAR_DISCONNECTED})
