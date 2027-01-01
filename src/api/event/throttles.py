from django.core.cache import caches
from rest_framework.throttling import SimpleRateThrottle


class WaitlistJoinThrottle(SimpleRateThrottle):
    """The endpoint is public and stores an address that may later be emailed."""

    cache = caches["throttle"]
    scope = "waitlist_join"
    rate = "10/hour"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}
