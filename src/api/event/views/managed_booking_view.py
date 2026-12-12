from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from event.exceptions import InvalidBookingLinkError
from event.serializers.managed_booking_serializer import ManagedBookingSerializer
from event.services import BookingManageService
from event.views.booking_change_errors import booking_change_error_response


class ManagedBookingView(APIView):
    """
    GET /api/v1/event/manage/<token>/
    -> public: the booking behind a guest's emailed link, and what they may still do to it.
    """

    permission_classes = [AllowAny]

    def get(self, request, token):
        try:
            booking = BookingManageService.booking_for_token(token)
        except InvalidBookingLinkError as error:
            return booking_change_error_response(error)

        return Response(
            {
                "booking": ManagedBookingSerializer(
                    BookingManageService.describe(booking)
                ).data
            },
            status=status.HTTP_200_OK,
        )
