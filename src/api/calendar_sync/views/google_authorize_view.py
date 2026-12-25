from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from calendar_sync.exceptions import GoogleNotConfiguredError
from calendar_sync.services import GoogleOAuthService
from core.message_bag import MessageBag


class GoogleAuthorizeView(APIView):
    """GET /api/v1/calendar-sync/google/authorize/ -> the Google consent page address to send the person to."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            url = GoogleOAuthService.authorization_url(request.user)
        except GoogleNotConfiguredError:
            return Response(
                {"_message": MessageBag.GOOGLE_CALENDAR_NOT_CONFIGURED},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response({"authorization_url": url})
