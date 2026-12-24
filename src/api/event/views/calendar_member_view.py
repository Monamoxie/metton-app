from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import (
    CalendarMemberNotFoundError,
    CalendarOwnerAccessError,
    CalendarUserNotFoundError,
)
from event.serializers.calendar_serializer import (
    CalendarMemberSerializer,
    CalendarMemberWriteSerializer,
)
from event.services import CalendarAccessService, CalendarManagementService, CalendarMemberService
from identity.models.user import User
from workspace.exceptions import MembershipNotFoundError


class CalendarMemberView(APIView):
    """
    GET    /api/v1/event/calendars/<id>/members/          -> the access list (anyone who can see the calendar)
    POST   /api/v1/event/calendars/<id>/members/          -> {user_id or email, level: view|edit}: add, or change level
    DELETE /api/v1/event/calendars/<id>/members/<user_id>/ -> take someone off the list

    Changing the list is for the owner of a personal calendar, or workspace Owner and
    Admin for a team's. On a team calendar the person must already be a member of its
    workspace; a personal calendar can be lent to anyone with an account (404 if the id
    is unknown, 422 for the owner themself).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, calendar_id):
        calendar = CalendarManagementService.get_for(request.user, calendar_id)
        if not calendar:
            return self._not_found("Calendar")
        return Response(
            {
                "_message": MessageBag.DATA_RETURNED_SUCCESSFULLY,
                "members": CalendarMemberSerializer(CalendarMemberService.list_for(calendar), many=True).data,
            }
        )

    def post(self, request, calendar_id):
        calendar = self._editable_calendar(request, calendar_id)
        if isinstance(calendar, Response):
            return calendar

        serializer = CalendarMemberWriteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        user_id = serializer.validated_data.get("user_id")
        if not user_id:
            # Looked up by email: an unknown address is the same 404 as an unknown id
            person = User.objects.filter(email__iexact=serializer.validated_data["email"]).first()
            if person is None:
                return self._not_found("User")
            user_id = person.public_id

        try:
            member = CalendarMemberService.set_access(
                calendar,
                user_id,
                serializer.validated_data["level"],
                actor=request.user,
            )
        except CalendarOwnerAccessError:
            return Response(
                {"_message": MessageBag.CALENDAR_OWNER_ALREADY_HAS_ACCESS},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        except MembershipNotFoundError:
            return self._not_found("Workspace member")
        except CalendarUserNotFoundError:
            return self._not_found("User")

        return Response(
            {
                "_message": MessageBag.UPDATED_SUCCESSFULLY.format(data="Access"),
                "member": CalendarMemberSerializer(member).data,
            }
        )

    def delete(self, request, calendar_id, user_id):
        calendar = self._editable_calendar(request, calendar_id)
        if isinstance(calendar, Response):
            return calendar
        try:
            CalendarMemberService.remove(calendar, user_id, actor=request.user)
        except CalendarMemberNotFoundError:
            return self._not_found("Calendar member")
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Access")})

    def _editable_calendar(self, request, calendar_id):
        """The calendar if the user may change its access list; else the Response to send back
        (404 if they can't see it, 403 if they can see it but not change who is on it)."""
        calendar = CalendarManagementService.get_for(request.user, calendar_id)
        if not calendar:
            return self._not_found("Calendar")
        if not CalendarAccessService.can_manage_access(calendar, request.user):
            self.permission_denied(request)
        return calendar

    @staticmethod
    def _not_found(what):
        return Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data=what)},
            status=status.HTTP_404_NOT_FOUND,
        )
