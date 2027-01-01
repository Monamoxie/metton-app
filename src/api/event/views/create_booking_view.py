from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import (
    BookingConflictError,
    BookingLengthError,
    BookingOutsideHoursError,
)
from event.serializers.booking_create_serializer import BookingCreateSerializer
from event.serializers.booking_serializer import BookingSerializer
from event.services import BookingService
from event.services.event_type_service import EventTypeService
from event.views.public_calendar import find_bookable_calendar
from identity.models.user import User


class CreateBookingView(APIView):
    """
    POST /api/v1/event/<public_id>/book/    (optional body field `calendar`: id from a booking link)
    -> public, unauthenticated — a guest booking time with this host, on the calendar the
    link names (judged by its hours and buffers) or on their default one.
    """

    permission_classes = [AllowAny]

    def post(self, request, public_id):
        host = User.objects.filter(public_id=public_id).first()
        if not host:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="User")},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = BookingCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )

        calendar = None
        if request.data.get("calendar"):
            calendar = find_bookable_calendar(host, request.data["calendar"])
            if calendar is None:
                return Response(
                    {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
                    status=status.HTTP_404_NOT_FOUND,
                )

        event_type = None
        if serializer.validated_data.get("event_type"):
            event_type = EventTypeService.find_bookable(
                host, serializer.validated_data["event_type"]
            )
            if event_type is None:
                return Response(
                    {"_message": MessageBag.DATA_NOT_FOUND.format(data="Event type")},
                    status=status.HTTP_404_NOT_FOUND,
                )

        try:
            booking = BookingService.create_booking(
                host, serializer.validated_data, calendar=calendar, event_type=event_type
            )
        except BookingLengthError:
            return Response(
                {"_message": "That isn't the length of this meeting."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except BookingOutsideHoursError:
            return Response(
                {
                    "_message": "That time is outside the host's working hours. Please choose another time."
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except BookingConflictError:
            return Response(
                {
                    "_message": "This time slot is no longer available. Please choose another time."
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Booking"),
                "booking": BookingSerializer(booking).data,
            },
            status=status.HTTP_201_CREATED,
        )
