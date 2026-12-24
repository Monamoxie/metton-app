from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.enums import CalendarKind
from event.serializers.calendar_block_serializer import (
    CalendarBlockListSerializer,
    CalendarBlockWriteSerializer,
)
from event.services import CalendarAccessService, CalendarBlockService, CalendarManagementService


class CalendarBlockView(APIView):
    """
    GET  /api/v1/event/calendars/<id>/blocks/ -> blocks that haven't ended (anyone who can see the calendar)
    POST /api/v1/event/calendars/<id>/blocks/ -> {title, start, end}: block that time for everyone who can
         see the calendar. Owner and Admin only. The answer lists, per person, how many confirmed
         bookings already sit inside it (they are kept; guests and titles are never shared).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, calendar_id):
        calendar = self._team_calendar(request, calendar_id)
        if isinstance(calendar, Response):
            return calendar
        return Response(
            {
                "_message": MessageBag.DATA_RETURNED_SUCCESSFULLY,
                "blocks": CalendarBlockListSerializer(
                    CalendarBlockService.list_upcoming(calendar), many=True
                ).data,
            }
        )

    def post(self, request, calendar_id):
        calendar = self._team_calendar(request, calendar_id)
        if isinstance(calendar, Response):
            return calendar
        if not CalendarAccessService.can_manage_access(calendar, request.user):
            self.permission_denied(request)

        serializer = CalendarBlockWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        block, affected = CalendarBlockService.create(
            calendar,
            request.user,
            serializer.validated_data["title"],
            serializer.validated_data["start"],
            serializer.validated_data["end"],
        )
        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Block"),
                "block": CalendarBlockListSerializer(block).data,
                "affected": affected,
            },
            status=status.HTTP_201_CREATED,
        )

    @staticmethod
    def _team_calendar(request, calendar_id):
        calendar = CalendarManagementService.get_for(request.user, calendar_id)
        if calendar is None:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
                status=status.HTTP_404_NOT_FOUND,
            )
        if calendar.kind != CalendarKind.TEAM.value:
            return Response(
                {"_message": MessageBag.CALENDAR_BLOCK_NOT_TEAM},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        return calendar
