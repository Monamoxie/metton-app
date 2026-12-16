from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import CalendarDefaultError
from event.policies import CanManageCalendar
from event.serializers.calendar_serializer import CalendarSerializer, CalendarUpdateSerializer
from event.services import CalendarManagementService


class CalendarDetailView(APIView):
    """
    GET    /api/v1/event/calendars/<id>/ -> one calendar the user can see
    PATCH  /api/v1/event/calendars/<id>/ -> rename, change timezone/language/buffers, make default
    DELETE /api/v1/event/calendars/<id>/ -> delete (the default one can't be deleted)

    A calendar the user can't see is a 404; one they can see but not change is a 403.
    """

    permission_classes = [IsAuthenticated]

    def _find(self, request, calendar_id):
        return CalendarManagementService.get_for(request.user, calendar_id)

    @staticmethod
    def _not_found():
        return Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
            status=status.HTTP_404_NOT_FOUND,
        )

    def get(self, request, calendar_id):
        calendar = self._find(request, calendar_id)
        if not calendar:
            return self._not_found()
        return Response(
            {
                "_message": MessageBag.DATA_RETURNED_SUCCESSFULLY,
                "calendar": CalendarSerializer(calendar).data,
            }
        )

    def patch(self, request, calendar_id):
        calendar = self._find(request, calendar_id)
        if not calendar:
            return self._not_found()
        self._require_manage(request, calendar)

        serializer = CalendarUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        calendar = CalendarManagementService.update(calendar, **serializer.validated_data)
        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Calendar"),
                "calendar": CalendarSerializer(calendar).data,
            }
        )

    def delete(self, request, calendar_id):
        calendar = self._find(request, calendar_id)
        if not calendar:
            return self._not_found()
        self._require_manage(request, calendar)

        try:
            CalendarManagementService.delete(calendar)
        except CalendarDefaultError:
            return Response(
                {"_message": MessageBag.CALENDAR_DEFAULT_CANNOT_BE_DELETED},
                status=status.HTTP_409_CONFLICT,
            )
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Calendar")})

    def _require_manage(self, request, calendar):
        # Raises PermissionDenied (403) through DRF when the policy says no
        if not CanManageCalendar().has_object_permission(request, self, calendar):
            self.permission_denied(request)
