from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.serializers.booking_serializer import BookingSerializer
from event.views.manageable_booking import find_manageable_booking


class BookingThankYouSerializer(serializers.Serializer):
    skip = serializers.BooleanField()


class BookingThankYouView(APIView):
    """
    PATCH /api/v1/event/bookings/<booking_id>/thank-you/ {"skip": true|false}
    -> turn the after-meeting thank-you email off (or back on) for this one booking. The host,
    or anyone allowed to edit its calendar, may. It still only goes out when the host's own
    setting and the schedule allow it.
    """

    permission_classes = [IsAuthenticated]

    def patch(self, request, booking_id):
        serializer = BookingThankYouSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        booking = find_manageable_booking(request.user, booking_id)
        if isinstance(booking, Response):
            return booking

        booking.skip_thank_you = serializer.validated_data["skip"]
        booking.save(update_fields=["skip_thank_you"])
        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Booking"),
                "booking": BookingSerializer(booking).data,
            }
        )
