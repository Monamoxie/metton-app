from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import NoShowNotAllowedError
from event.serializers.booking_serializer import BookingSerializer
from event.services import BookingService
from event.views.manageable_booking import find_manageable_booking


class BookingNoShowSerializer(serializers.Serializer):
    no_show = serializers.BooleanField()


class BookingNoShowView(APIView):
    """
    PATCH /api/v1/event/bookings/<booking_id>/no-show/ {"no_show": true|false}
    -> record (or take back) that the guest did not turn up. The host, or anyone allowed to
    edit the booking's calendar, may. The guest is not told.
    """

    permission_classes = [IsAuthenticated]

    def patch(self, request, booking_id):
        serializer = BookingNoShowSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        booking = find_manageable_booking(request.user, booking_id)
        if isinstance(booking, Response):
            return booking

        try:
            booking = BookingService.set_no_show(booking, serializer.validated_data["no_show"])
        except NoShowNotAllowedError:
            return Response(
                {"_message": MessageBag.NO_SHOW_NOT_ALLOWED},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Booking"),
                "booking": BookingSerializer(booking).data,
            }
        )
