import secrets
from datetime import timedelta

from django.utils import timezone

from event.views.public_calendar import find_bookable_calendar
from widget.exceptions import InvalidWidgetCalendarError, WidgetKeyLimitError
from widget.models import WidgetKey
from widget.defaults import DEFAULT_OPTIONS

MAX_ACTIVE_KEYS = 10
LAST_USED_REFRESH = timedelta(minutes=1)


class WidgetKeyService:
    @staticmethod
    def new_key_text() -> str:
        return "wk_" + secrets.token_urlsafe(18)

    @staticmethod
    def active_for(user):
        return WidgetKey.objects.filter(user=user, revoked_at__isnull=True)

    @classmethod
    def get_owned(cls, user, key_id):
        """One of the user's own active keys, or None. Someone else's looks the same as a missing one."""
        return cls.active_for(user).filter(id=key_id).first()

    @staticmethod
    def _check_calendar(user, options):
        if options.get("calendar") and find_bookable_calendar(user, options["calendar"]) is None:
            raise InvalidWidgetCalendarError()

    @classmethod
    def create(cls, user, data) -> WidgetKey:
        if cls.active_for(user).count() >= MAX_ACTIVE_KEYS:
            raise WidgetKeyLimitError()
        options = {**DEFAULT_OPTIONS, **data.get("options", {})}
        cls._check_calendar(user, options)
        return WidgetKey.objects.create(
            user=user,
            name=data["name"],
            key=cls.new_key_text(),
            allowed_origins=data.get("allowed_origins", []),
            options=options,
        )

    @classmethod
    def update(cls, widget_key, data) -> WidgetKey:
        if "options" in data:
            options = {**DEFAULT_OPTIONS, **(widget_key.options or {}), **data["options"]}
            cls._check_calendar(widget_key.user, options)
            widget_key.options = options
        widget_key.name = data.get("name", widget_key.name)
        if "allowed_origins" in data:
            widget_key.allowed_origins = data["allowed_origins"]
        widget_key.save()
        return widget_key

    @classmethod
    def regenerate(cls, widget_key) -> WidgetKey:
        """A new key text; the old one stops working at once."""
        widget_key.key = cls.new_key_text()
        widget_key.save(update_fields=["key"])
        return widget_key

    @staticmethod
    def revoke(widget_key) -> None:
        widget_key.revoked_at = timezone.now()
        widget_key.save(update_fields=["revoked_at"])

    @staticmethod
    def find_active(key_text):
        return WidgetKey.objects.select_related("user").filter(
            key=key_text, revoked_at__isnull=True, user__is_active=True
        ).first()

    @staticmethod
    def touch(widget_key) -> None:
        """Note that the key was used, at most once a minute so busy sites don't cause a write per request."""
        now = timezone.now()
        if widget_key.last_used_at is None or now - widget_key.last_used_at > LAST_USED_REFRESH:
            WidgetKey.objects.filter(pk=widget_key.pk).update(last_used_at=now)
