from datetime import datetime, time, timedelta, timezone

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.views.calendar_filter import resolve_calendar_filter
from event.serializers.calendar_booking_serializer import CalendarBookingSerializer
from event.serializers.calendar_unavailable_serializer import (
    CalendarUnavailableSerializer,
)
from event.serializers.calendar_block_serializer import CalendarBlockSerializer
from event.services import CalendarBlockService, CalendarService


class CalendarView(APIView):
    """
    GET /api/v1/event/calendar/?start=YYYY-MM-DD&end=YYYY-MM-DD[&calendar=<id>]
    -> the requester's own bookings (one entry per occurrence), unavailable days and
    working-hour windows in range, plus `blocks`: time a team calendar has blocked for them.
    Results include a day either side of the range, since start/end are the viewer's local
    dates and the server doesn't know their timezone.
    With `calendar`, that calendar's bookings, unavailable days and working hours (those
    of its own schedule; none if it has not set any).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            start_date = datetime.strptime(
                request.query_params.get("start", ""), "%Y-%m-%d"
            ).date()
            end_date = datetime.strptime(
                request.query_params.get("end", ""), "%Y-%m-%d"
            ).date()
        except ValueError:
            return Response(
                {"_message": MessageBag.DATA_IS_INVALID.format(data="start/end")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if end_date < start_date or (
            (end_date - start_date).days > CalendarService.MAX_RANGE_DAYS
        ):
            return Response(
                {"_message": MessageBag.DATA_IS_INVALID.format(data="end")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        calendar, error = resolve_calendar_filter(request)
        if error:
            return error

        return Response(
            {
                "bookings": CalendarBookingSerializer(
                    CalendarService.get_bookings(
                        request.user, start_date, end_date, calendar=calendar
                    ),
                    many=True,
                ).data,
                "unavailable": CalendarUnavailableSerializer(
                    CalendarService.get_unavailable(
                        request.user, start_date, end_date, calendar=calendar
                    ),
                    many=True,
                ).data,
                "blocks": CalendarBlockSerializer(
                    CalendarBlockService.for_user(
                        request.user,
                        datetime.combine(
                            start_date - timedelta(days=1), time.min, tzinfo=timezone.utc
                        ),
                        datetime.combine(
                            end_date + timedelta(days=2), time.min, tzinfo=timezone.utc
                        ),
                    ),
                    many=True,
                ).data,
                "working_hours": CalendarUnavailableSerializer(
                    CalendarService.get_working_hours(
                        request.user, start_date, end_date, calendar=calendar
                    ),
                    many=True,
                ).data,
            },
            status=status.HTTP_200_OK,
        )
