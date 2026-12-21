from uuid import UUID

from rest_framework import status
from rest_framework.response import Response

from core.message_bag import MessageBag
from event.services import CalendarManagementService


def resolve_calendar_filter(request):
    """Read the optional ?calendar=<id> filter of the dashboard calendar endpoints.

    Returns (calendar, None) - calendar is None when no filter was sent - or
    (None, response) with the error to send back: 422 for a malformed id, 404 for a
    calendar the user can't see, same as the calendar endpoints themselves."""
    raw = request.query_params.get("calendar")
    if not raw:
        return None, None
    try:
        public_id = UUID(raw)
    except ValueError:
        return None, Response(
            {"_message": MessageBag.DATA_IS_INVALID.format(data="calendar")},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    calendar = CalendarManagementService.get_for(request.user, public_id)
    if calendar is None:
        return None, Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
            status=status.HTTP_404_NOT_FOUND,
        )
    return calendar, None


def resolve_calendar_filters(request):
    """Like resolve_calendar_filter, for endpoints that take several: ?calendar=<id>
    may be repeated. Returns (calendars, None), with calendars None when no filter was
    sent, or (None, response) with the first error found."""
    raw_ids = [raw for raw in request.query_params.getlist("calendar") if raw]
    if not raw_ids:
        return None, None
    calendars = []
    for raw in raw_ids:
        try:
            public_id = UUID(raw)
        except ValueError:
            return None, Response(
                {"_message": MessageBag.DATA_IS_INVALID.format(data="calendar")},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        calendar = CalendarManagementService.get_for(request.user, public_id)
        if calendar is None:
            return None, Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
                status=status.HTTP_404_NOT_FOUND,
            )
        calendars.append(calendar)
    return calendars, None
