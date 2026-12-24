from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.exceptions import CalendarBlockNotFoundError
from event.services import CalendarAccessService, CalendarBlockService, CalendarManagementService


class CalendarBlockDetailView(APIView):
    """
    DELETE /api/v1/event/calendars/<id>/blocks/<block_id>/ -> lift a block (Owner and Admin only).
    People are bookable again for that time straight away.
    """

    permission_classes = [IsAuthenticated]

    def delete(self, request, calendar_id, block_id):
        calendar = CalendarManagementService.get_for(request.user, calendar_id)
        if calendar is None:
            return self._not_found("Calendar")
        if not CalendarAccessService.can_manage_access(calendar, request.user):
            self.permission_denied(request)
        try:
            CalendarBlockService.delete(calendar, block_id)
        except CalendarBlockNotFoundError:
            return self._not_found("Block")
        return Response({"_message": MessageBag.DELETED_SUCCESSFULLY.format(data="Block")})

    @staticmethod
    def _not_found(what):
        return Response(
            {"_message": MessageBag.DATA_NOT_FOUND.format(data=what)},
            status=status.HTTP_404_NOT_FOUND,
        )
