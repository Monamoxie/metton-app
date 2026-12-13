from rest_framework import status
from rest_framework.response import Response

from core.message_bag import MessageBag
from event.exceptions import (
    BookingConflictError,
    BookingInPastError,
    BookingNotActiveError,
    BookingNotReschedulableError,
    BookingOutsideHoursError,
    InvalidBookingLinkError,
)

# One place that turns a cancel/reschedule domain error into its HTTP answer, so the host's
# and the guest's endpoints can't drift apart.
_ERRORS = {
    BookingNotActiveError: (
        status.HTTP_409_CONFLICT,
        "This booking has already been cancelled or declined.",
    ),
    BookingInPastError: (
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "This booking has already started or finished, so it can't be changed.",
    ),
    BookingNotReschedulableError: (
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "A repeating booking can't be rescheduled. Cancel it and book again.",
    ),
    BookingOutsideHoursError: (
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "That time is outside the host's working hours. Please choose another time.",
    ),
    BookingConflictError: (
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "This time slot is no longer available. Please choose another time.",
    ),
}


def booking_change_error_response(error: Exception) -> Response:
    if isinstance(error, InvalidBookingLinkError):
        return Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data="Booking")},
            status=status.HTTP_404_NOT_FOUND,
        )

    http_status, message = _ERRORS[type(error)]
    return Response({"_message": message}, status=http_status)


HANDLED_ERRORS = tuple(_ERRORS) + (InvalidBookingLinkError,)
