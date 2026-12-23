from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import CalendarWorkspaceError
from event.serializers.calendar_serializer import CalendarCreateSerializer, CalendarSerializer
from event.services import CalendarManagementService


class CalendarListView(APIView):
    """
    GET  /api/v1/event/calendars/ -> the user's own calendars plus those of their workspaces
    POST /api/v1/event/calendars/ -> create a personal calendar, or a team one with
                                     kind="team" and workspace=<slug> (Owner/Admin/Manager only)
    """

    permission_classes = [IsAuthenticated]

    def get(self, request):
        calendars = CalendarManagementService.list_for(request.user)
        return Response(
            {
                "_message": MessageBag.DATA_RETURNED_SUCCESSFULLY,
                "calendars": CalendarSerializer(calendars, many=True, context={"request": request}).data,
            }
        )

    def post(self, request):
        serializer = CalendarCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        data = serializer.validated_data
        try:
            calendar = CalendarManagementService.create(
                request.user,
                name=data["name"],
                kind=data["kind"],
                workspace_slug=data.get("workspace"),
                timezone=data["timezone"],
                is_default=data["is_default"],
                language=data["language"],
                buffer_before_minutes=data["buffer_before_minutes"],
                buffer_after_minutes=data["buffer_after_minutes"],
            )
        except CalendarWorkspaceError:
            return Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Workspace")},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            {
                "_message": MessageBag.CREATED_SUCCESSFULLY.format(data="Calendar"),
                "calendar": CalendarSerializer(calendar, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )
