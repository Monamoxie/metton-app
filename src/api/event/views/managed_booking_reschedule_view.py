from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.serializers.booking_reschedule_serializer import BookingRescheduleSerializer
from event.serializers.managed_booking_serializer import ManagedBookingSerializer
from event.services import BookingManageService, BookingService
from event.views.booking_change_errors import (
    HANDLED_ERRORS,
    booking_change_error_response,
)


class ManagedBookingRescheduleView(APIView):
    """
    POST /api/v1/event/manage/<token>/reschedule/
    -> public: the guest moves a one-off booking to a new time through their emailed link.
    """

    permission_classes = [AllowAny]

    def post(self, request, token):
        serializer = BookingRescheduleSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )

        try:
            booking = BookingManageService.booking_for_token(token)
            booking = BookingService.reschedule_booking(
                booking, serializer.validated_data
            )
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
