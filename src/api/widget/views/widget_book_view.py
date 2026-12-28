from rest_framework import status
from rest_framework.response import Response

from core.message_bag import MessageBag
from event.exceptions import BookingConflictError, BookingOutsideHoursError
from event.serializers.booking_create_serializer import BookingCreateSerializer
from event.serializers.booking_serializer import BookingSerializer
from event.services import BookingService
from widget.throttles import WidgetBookThrottle, WidgetKeyBookThrottle
from widget.views.widget_public_view import WidgetPublicView


class WidgetBookView(WidgetPublicView):
    """
    POST /api/v1/widget/<key>/book/
    -> public, key-checked — a visitor books time with the host, on the calendar the widget is
    set to. Same rules and emails as booking from the host's own page. Limited per visitor and
    per key.
    """

    throttle_classes = [WidgetBookThrottle, WidgetKeyBookThrottle]

    def post(self, request, key):
        widget_key = request.widget_key
        calendar, error = self.calendar_for(widget_key)
        if error:
            return error

        serializer = BookingCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        try:
            booking = BookingService.create_booking(
                widget_key.user, serializer.validated_data, calendar=calendar
            )
        except BookingOutsideHoursError:
            return Response(
                {"_message": "That time is outside the host's working hours. Please choose another time."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except BookingConflictError:
            return Response(
                {"_message": "This time slot is no longer available. Please choose another time."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Booking"),
                "booking": BookingSerializer(booking).data,
            },
            status=status.HTTP_201_CREATED,
        )
