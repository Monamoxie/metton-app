from datetime import datetime

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.enums import CalendarKind
from event.serializers.team_availability_serializer import TeamAvailabilitySerializer
from event.services import CalendarManagementService, CalendarService, TeamAvailabilityService


class TeamAvailabilityView(APIView):
    """
    GET /api/v1/event/calendars/<id>/team-availability/?start=YYYY-MM-DD&end=YYYY-MM-DD
    -> for a team calendar, each person's busy times and working hours, and the windows
    when everyone is free at once. Anyone who can see the calendar may read it; busy
    times carry no titles or guests. Ranges run a day either side, as on the dashboard.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, calendar_id):
        calendar = CalendarManagementService.get_for(request.user, calendar_id)
        if calendar is None:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
                status=status.HTTP_404_NOT_FOUND,
            )
        if calendar.kind != CalendarKind.TEAM.value:
            return Response(
                {"_message": MessageBag.CALENDAR_NOT_TEAM},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        try:
            start_date = datetime.strptime(request.query_params.get("start", ""), "%Y-%m-%d").date()
            end_date = datetime.strptime(request.query_params.get("end", ""), "%Y-%m-%d").date()
        except ValueError:
            return self._invalid("start/end")
        if end_date < start_date or (end_date - start_date).days > CalendarService.MAX_RANGE_DAYS:
            return self._invalid("end")

        return Response(
            TeamAvailabilitySerializer(
                TeamAvailabilityService.get(calendar, start_date, end_date)
            ).data,
            status=status.HTTP_200_OK,
        )

    @staticmethod
    def _invalid(field: str):
        return Response(
            {"_message": MessageBag.DATA_IS_INVALID.format(data=field)},
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )
