from rest_framework.response import Response

from event.serializers.public_profile_serializer import PublicProfileSerializer
from widget.defaults import DEFAULT_OPTIONS
from widget.throttles import WidgetReadThrottle
from widget.views.widget_public_view import WidgetPublicView


class WidgetConfigView(WidgetPublicView):
    """
    GET /api/v1/widget/<key>/config/
    -> public, key-checked — what the widget needs to draw itself: the host's public
    profile, the look the host chose, and the timezone of the calendar it books on.
    """

    throttle_classes = [WidgetReadThrottle]

    def get(self, request, key):
        widget_key = request.widget_key
        calendar, error = self.calendar_for(widget_key)
        if error:
            return error

        data = {
            "profile": PublicProfileSerializer(widget_key.user).data,
            "options": {**DEFAULT_OPTIONS, **(widget_key.options or {})},
        }
        if calendar:
            data["calendar"] = {"name": calendar.name, "timezone": calendar.timezone}
        return Response(data)
