from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import WaitlistFullError, WaitlistNotNeededError
from event.serializers.waitlist_join_serializer import WaitlistJoinSerializer
from event.services import WaitlistService
from event.throttles import WaitlistJoinThrottle
from event.views.public_calendar import find_bookable_calendar
from identity.models.user import User


class WaitlistView(APIView):
    """
    POST /api/v1/event/<public_id>/waitlist/ {email, date, user_timezone, duration[, calendar]}
    -> public: ask to be emailed if a time frees up on a fully booked day.
    """

    permission_classes = [AllowAny]
    throttle_classes = [WaitlistJoinThrottle]

    def post(self, request, public_id):
        host = User.objects.filter(public_id=public_id).first()
        if not host:
            return self._not_found("User")

        serializer = WaitlistJoinSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)
        data = serializer.validated_data

        calendar = None
        if request.data.get("calendar"):
            calendar = find_bookable_calendar(host, request.data["calendar"])
            if calendar is None:
                return self._not_found("Calendar")

        try:
            WaitlistService.join(
                host,
                data["email"],
                data["date"],
                data["user_timezone"],
                data["duration"],
                calendar=calendar,
            )
        except WaitlistNotNeededError:
            return self._refuse(MessageBag.WAITLIST_NOT_NEEDED)
        except WaitlistFullError:
            return self._refuse(MessageBag.WAITLIST_FULL)

        # The same answer whether or not the address was already on the list
        return Response({"_message": MessageBag.WAITLIST_JOINED}, status=status.HTTP_201_CREATED)

    @staticmethod
    def _not_found(what: str):
        return Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data=what)},
            status=status.HTTP_404_NOT_FOUND,
        )

    @staticmethod
    def _refuse(message):
        return Response({"_message": message}, status=status.HTTP_409_CONFLICT)
