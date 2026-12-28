from django.conf import settings
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import BasePermission

from core.message_bag import MessageBag
from widget.exceptions import InvalidOriginError
from widget.services import WidgetKeyService, WidgetOriginService


class WidgetKeyPermission(BasePermission):
    """Lets a call through only when its key is active and the browser says it comes from a
    website the host approved. On success the key is on `request.widget_key`.

    The website comes from the browser's own `Origin` header. A script outside a browser can
    send any value, so this stops other people's websites, not determined abuse; the rate
    limits are the defence against that."""

    def has_permission(self, request, view):
        widget_key = WidgetKeyService.find_active(view.kwargs.get("key", ""))
        if widget_key is None:
            raise NotFound(MessageBag.WIDGET_KEY_NOT_FOUND)

        origin = WidgetOriginService.from_request(request)
        if origin is None or origin not in self._approved(widget_key):
            raise PermissionDenied(MessageBag.WIDGET_ORIGIN_NOT_ALLOWED)

        WidgetKeyService.touch(widget_key)
        request.widget_key = widget_key
        return True

    @staticmethod
    def _approved(widget_key) -> list:
        """The host's approved websites, plus our own site so the dashboard preview works."""
        approved = list(widget_key.allowed_origins or [])
        if settings.FRONTEND_BASE_URL:
            try:
                approved.append(WidgetOriginService.normalize(settings.FRONTEND_BASE_URL))
            except InvalidOriginError:
                pass
        return approved
