from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.serializers.public_event_type_serializer import PublicEventTypeSerializer
from event.serializers.public_profile_serializer import PublicProfileSerializer
from event.services.event_type_service import EventTypeService
from event.views.public_calendar import find_bookable_calendar
from identity.models.user import User


class PublicProfileView(APIView):
    """
    GET /api/v1/event/<public_id>/public-profile/[?calendar=<id>]
    -> public, unauthenticated — the host's public booking-page profile, plus the name and
    timezone of the calendar a booking link points at when it names one.
    """

    permission_classes = [AllowAny]

    def get(self, request, public_id):
        user = User.objects.filter(public_id=public_id).first()
        if not user:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="User")},
                status=status.HTTP_404_NOT_FOUND,
            )

        data = {"profile": PublicProfileSerializer(user).data}
        if request.query_params.get("calendar"):
            calendar = find_bookable_calendar(user, request.query_params["calendar"])
            if calendar is None:
                return Response(
                    {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
                    status=status.HTTP_404_NOT_FOUND,
                )
            data["calendar"] = {"id": str(calendar.public_id), "name": calendar.name, "timezone": calendar.timezone}
        else:
            data["event_types"] = PublicEventTypeSerializer(
                EventTypeService.list_for(user).filter(is_active=True), many=True
            ).data

        return Response(data, status=status.HTTP_200_OK)
