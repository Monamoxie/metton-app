from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.enums import EventTypes
from event.models import Event
from event.serializers.booking_serializer import BookingSerializer
from event.services import BookingService
from event.views.booking_change_errors import (
    HANDLED_ERRORS,
    booking_change_error_response,
)


class BookingCancelView(APIView):
    """
    POST /api/v1/event/bookings/<booking_id>/cancel/
    -> the host cancels one of their own bookings. The guest is emailed.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request, booking_id):
        booking = Event.objects.filter(
            id=booking_id, user=request.user, type=EventTypes.PUBLIC.value
        ).first()
        if not booking:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Booking")},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            booking = BookingService.cancel_booking(booking, cancelled_by="host")
        except HANDLED_ERRORS as error:
            return booking_change_error_response(error)

        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Booking"),
                "booking": BookingSerializer(booking).data,
            },
            status=status.HTTP_200_OK,
        )
