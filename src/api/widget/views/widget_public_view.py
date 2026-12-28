from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from core.message_bag import MessageBag
from event.views.public_calendar import find_bookable_calendar
from widget.policies import WidgetKeyPermission


class WidgetPublicView(APIView):
    """Base for the calls a widget makes from a host's website. No login: the key and the
    website it comes from are the check (WidgetKeyPermission)."""

    authentication_classes = []
    permission_classes = [WidgetKeyPermission]

    @staticmethod
    def calendar_for(widget_key):
        """(calendar, error response). The calendar the widget books on, None for the host's
        default one. A calendar the host has since deleted is an error, so a widget never
        quietly books on a different calendar than the host chose."""
        wanted = (widget_key.options or {}).get("calendar")
        if not wanted:
            return None, None
        calendar = find_bookable_calendar(widget_key.user, wanted)
        if calendar is None:
            return None, Response(
                {"_message": MessageBag.DATA_NOT_FOUND.format(data="Calendar")},
                status=status.HTTP_404_NOT_FOUND,
            )
        return calendar, None
