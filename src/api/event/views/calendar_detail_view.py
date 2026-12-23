from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.enums import CalendarKind
from event.exceptions import CalendarDefaultError, CalendarInUseError, CalendarNotTeamError
from event.policies import CanManageCalendar
from event.services import CalendarAccessService
from event.serializers.calendar_serializer import CalendarSerializer, CalendarUpdateSerializer
from event.services import CalendarManagementService


class CalendarDetailView(APIView):
    """
    GET    /api/v1/event/calendars/<id>/ -> one calendar the user can see
    PATCH  /api/v1/event/calendars/<id>/ -> rename, change timezone/language/buffers, make default
    DELETE /api/v1/event/calendars/<id>/ -> delete (not the default one, nor one that still has bookings)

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
                "calendar": CalendarSerializer(calendar, context={"request": request}).data,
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

        # Form posts report an unsent checkbox as False, so keep only what was really sent
        changes = {key: value for key, value in serializer.validated_data.items() if key in request.data}

        if (
            "is_restricted" in changes
            and calendar.kind == CalendarKind.TEAM.value
            and not CalendarAccessService.can_manage_access(calendar, request.user)
        ):
            self.permission_denied(request)

        if changes.get("is_default") and not CalendarAccessService.can_administer(
            calendar, request.user
        ):
            self.permission_denied(request)

        try:
            calendar = CalendarManagementService.update(calendar, actor=request.user, **changes)
        except CalendarNotTeamError:
            return Response(
                {"_message": MessageBag.CALENDAR_NOT_TEAM},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Calendar"),
                "calendar": CalendarSerializer(calendar, context={"request": request}).data,
            }
        )

    def delete(self, request, calendar_id):
        calendar = self._find(request, calendar_id)
        if not calendar:
            return self._not_found()
        self._require_manage(request, calendar)
        if not CalendarAccessService.can_administer(calendar, request.user):
            self.permission_denied(request)

        try:
            CalendarManagementService.delete(calendar, actor=request.user)
        except CalendarDefaultError:
            return Response(
                {"_message": MessageBag.CALENDAR_DEFAULT_CANNOT_BE_DELETED},
                status=status.HTTP_409_CONFLICT,
            )
        except CalendarInUseError:
            return Response(
                {"_message": MessageBag.CALENDAR_IN_USE},
                status=status.HTTP_409_CONFLICT,
            )
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Calendar")})

    def _require_manage(self, request, calendar):
        # Raises PermissionDenied (403) through DRF when the policy says no
        if not CanManageCalendar().has_object_permission(request, self, calendar):
            self.permission_denied(request)
