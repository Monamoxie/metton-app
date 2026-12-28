from datetime import datetime

from rest_framework import status
from rest_framework.response import Response

from core.message_bag import MessageBag
from event.exceptions import ScheduleNotFoundError
from event.serializers.available_slot_serializer import AvailableSlotSerializer
from event.services import AvailabilityService, ScheduleService
from widget.throttles import WidgetReadThrottle
from widget.views.widget_public_view import WidgetPublicView

MAX_RANGE_DAYS = 62


class WidgetSlotsView(WidgetPublicView):
    """
    GET /api/v1/widget/<key>/slots/?start=YYYY-MM-DD&end=YYYY-MM-DD[&duration=30]
    -> public, key-checked — the times a visitor can book, for the calendar the widget is
    set to. The length defaults to the host's choice. The range is capped, so one call
    can't ask the server to work out years of times.
    """

    throttle_classes = [WidgetReadThrottle]

    def get(self, request, key):
        widget_key = request.widget_key
        calendar, error = self.calendar_for(widget_key)
        if error:
            return error

        try:
            start_date = datetime.strptime(request.query_params.get("start", ""), "%Y-%m-%d").date()
            end_date = datetime.strptime(request.query_params.get("end", ""), "%Y-%m-%d").date()
        except ValueError:
            return self._invalid("start/end")

        default_duration = (widget_key.options or {}).get("duration", 30)
        try:
            duration = int(request.query_params.get("duration", default_duration))
        except ValueError:
            return self._invalid("duration")
        if not 15 <= duration <= 240:
            return self._invalid("duration")

        if end_date < start_date:
            return self._invalid("end")
        if (end_date - start_date).days > MAX_RANGE_DAYS:
            return Response(
                {"_message": MessageBag.WIDGET_RANGE_TOO_LONG.format(days=MAX_RANGE_DAYS)},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        try:
            schedule = (
                ScheduleService.get_for_calendar(calendar)
                if calendar
                else ScheduleService.get_default_for_user(widget_key.user)
            )
        except ScheduleNotFoundError:
            return Response({"slots": []})

        slots = AvailabilityService.get_available_slots(schedule, start_date, end_date, duration)
        return Response({"slots": AvailableSlotSerializer(slots, many=True).data})

    @staticmethod
    def _invalid(what):
        return Response(
            {"_message": MessageBag.DATA_IS_INVALID.format(data=what)},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
