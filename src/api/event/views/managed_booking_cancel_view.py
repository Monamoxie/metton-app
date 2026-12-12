from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.serializers.managed_booking_serializer import ManagedBookingSerializer
from event.services import BookingManageService, BookingService
from event.views.booking_change_errors import (
    HANDLED_ERRORS,
    booking_change_error_response,
)


class ManagedBookingCancelView(APIView):
    """
    POST /api/v1/event/manage/<token>/cancel/
    -> public: the guest cancels their booking through the link in their email.
    """

    permission_classes = [AllowAny]

    def post(self, request, token):
        try:
            booking = BookingManageService.booking_for_token(token)
            booking = BookingService.cancel_booking(booking, cancelled_by="guest")
        except HANDLED_ERRORS as error:
            return booking_change_error_response(error)

        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Booking"),
                "booking": ManagedBookingSerializer(
                    BookingManageService.describe(booking)
                ).data,
            },
            status=status.HTTP_200_OK,
        )
