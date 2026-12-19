from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.views.calendar_filter import resolve_calendar_filter
from event.serializers.calendar_booking_serializer import CalendarBookingSerializer
from event.services import CalendarService


class UpcomingBookingsView(APIView):
    """
    GET /api/v1/event/calendar/upcoming/?limit=10[&calendar=<id>]
    -> the requester's next confirmed and pending bookings in date order, one per
    booking (a repeating booking shows its next occurrence).
    """

    permission_classes = [IsAuthenticated]
    DEFAULT_LIMIT = 10
    MAX_LIMIT = 50

    def get(self, request):
        try:
            limit = int(request.query_params.get("limit", self.DEFAULT_LIMIT))
        except ValueError:
            limit = 0
        if not 1 <= limit <= self.MAX_LIMIT:
            return Response(
                {"_message": MessageBag.DATA_IS_INVALID.format(data="limit")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        calendar, error = resolve_calendar_filter(request)
        if error:
            return error

        return Response(
            {
                "bookings": CalendarBookingSerializer(
                    CalendarService.get_upcoming(request.user, limit, calendar=calendar),
                    many=True
                ).data
            },
            status=status.HTTP_200_OK,
        )
