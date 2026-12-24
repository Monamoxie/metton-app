from rest_framework import status
from rest_framework.response import Response

from core.message_bag import MessageBag
from event.enums import EventTypes
from event.models import Event
from event.services import CalendarAccessService


def find_manageable_booking(user, booking_id):
    """The booking if `user` may accept, decline or cancel it, else the Response to send back.
    Its host always may. So may anyone allowed to edit the booking's calendar, such as an
    assistant the owner lent it to. 404 if the user can't see the booking at all, 403 if
    they can see it (view-only access) but not act on it."""
    booking = (
        Event.objects.select_related("calendar")
        .filter(id=booking_id, type=EventTypes.PUBLIC.value)
        .first()
    )
    if booking is not None:
        if booking.user_id == user.id or CalendarAccessService.can_manage(booking.calendar, user):
            return booking
        if CalendarAccessService.can_view(booking.calendar, user):
            return Response(
                {"_message": MessageBag.ACTION_NOT_ALLOWED}, status=status.HTTP_403_FORBIDDEN
            )
    return Response(
        {"_message": MessageBag.DATA_NOT_FOUND.format(data="Booking")},
        status=status.HTTP_404_NOT_FOUND,
    )
