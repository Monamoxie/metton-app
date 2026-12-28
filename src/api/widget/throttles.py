from django.core.cache import caches
from rest_framework.throttling import SimpleRateThrottle


class _WidgetThrottle(SimpleRateThrottle):
    """Counts calls in the shared database cache. The key comes from WidgetKeyPermission,
    which runs first."""

    cache = caches["throttle"]

    def _key_id(self, request):
        return request.widget_key.pk


class WidgetReadThrottle(_WidgetThrottle):
    """Loading the widget and asking for times: one visitor, one key."""

    scope = "widget_read"
    rate = "120/min"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": f"{self._key_id(request)}:{self.get_ident(request)}"}


class WidgetBookThrottle(_WidgetThrottle):
    """Booking: one visitor, one key. Stops a single person filling a host's calendar."""

    scope = "widget_book"
    rate = "10/hour"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": f"{self._key_id(request)}:{self.get_ident(request)}"}


class WidgetKeyBookThrottle(_WidgetThrottle):
    """Booking: everyone together on one key. Stops many visitors, or a swarm, doing the same."""

    scope = "widget_key_book"
    rate = "200/hour"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": str(self._key_id(request))}
