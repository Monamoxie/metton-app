from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from core.message_bag import MessageBag
from event.enums import CalendarKind
from event.exceptions import ScheduleNotFoundError
from event.services import CalendarAccessService, ScheduleService
from event.views.calendar_filter import resolve_calendar_filter


def resolve_schedule(request, create: bool):
    """The schedule an authenticated schedule endpoint works on.

    Returns (schedule, None), (None, None) when there is none yet and `create` is False,
    or (None, response) to send back. Without ?calendar=<id> it is the requester's
    default schedule. With it, that personal calendar's own hours: 404 for a calendar they
    can't see, 403 if they can see it but not change it, 422 for a team calendar."""
    calendar, error = resolve_calendar_filter(request)
    if error:
        return None, error

    if calendar is None:
        if create:
            return ScheduleService.get_or_create_default_for_user(request.user), None
        try:
            return ScheduleService.get_default_for_user(request.user), None
        except ScheduleNotFoundError:
            return None, None

    if calendar.kind != CalendarKind.PERSONAL.value:
        return None, Response(
            {"_message": MessageBag.CALENDAR_NOT_PERSONAL},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
    if not CalendarAccessService.can_manage(calendar, request.user):
        raise PermissionDenied()

    if create:
        return ScheduleService.get_or_create_for_calendar(calendar), None
    try:
        return ScheduleService.get_for_calendar(calendar), None
    except ScheduleNotFoundError:
        return None, None
