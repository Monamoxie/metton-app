import re
from urllib.parse import urlsplit

from widget.exceptions import InvalidOriginError

LOCAL_HOSTS = {"localhost", "127.0.0.1"}
HOST_NAME = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*$")


class WidgetOriginService:
    """Website addresses ("origins"): what a host approves and what a browser reports."""

    @staticmethod
    def normalize(raw) -> str:
        """`https://Example.com/` -> `https://example.com`. Only the scheme, host and a
        non-default port count; anything else is refused so an approved entry can't be
        wider or narrower than the host thinks. Plain http is accepted for local testing only."""
        text = str(raw or "").strip()
        parts = urlsplit(text)
        host = (parts.hostname or "").lower()
        scheme = parts.scheme.lower()
        if not host or not HOST_NAME.match(host) or scheme not in ("https", "http"):
            raise InvalidOriginError(text)
        if parts.path not in ("", "/") or parts.query or parts.fragment or parts.username:
            raise InvalidOriginError(text)
        if scheme == "http" and host not in LOCAL_HOSTS:
            raise InvalidOriginError(text)
        try:
            port = parts.port
        except ValueError:
            raise InvalidOriginError(text)
        default_port = 443 if scheme == "https" else 80
        suffix = f":{port}" if port and port != default_port else ""
        return f"{scheme}://{host}{suffix}"

    @classmethod
    def from_request(cls, request):
        """The website the browser says the call came from: `Origin`, else the origin part of
        `Referer`. None when neither is there (not a browser) or it can't be read."""
        raw = request.headers.get("Origin") or request.headers.get("Referer")
        if not raw or raw == "null":
            return None
        parts = urlsplit(raw)
        try:
            return cls.normalize(f"{parts.scheme}://{parts.netloc}")
        except InvalidOriginError:
            return None
