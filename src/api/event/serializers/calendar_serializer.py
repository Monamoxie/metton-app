from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from rest_framework import serializers

from core.message_bag import MessageBag
from event.enums import CalendarAccessLevel, CalendarKind, CalendarLanguage
from event.models import Calendar, CalendarMember


def _validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise serializers.ValidationError(MessageBag.DATA_IS_INVALID.format(data="timezone"))
    return value


MAX_BUFFER_MINUTES = 240


def _buffer_field(**kwargs):
    return serializers.IntegerField(min_value=0, max_value=MAX_BUFFER_MINUTES, **kwargs)


class CalendarSerializer(serializers.ModelSerializer):
    """What the API returns for a calendar. `workspace` is the workspace slug, or null."""

    id = serializers.UUIDField(source="public_id", read_only=True)
    workspace = serializers.SlugRelatedField(slug_field="slug", read_only=True)
    owner = serializers.SerializerMethodField()
    booking_url = serializers.SerializerMethodField()

    def get_booking_url(self, calendar):
        """The public booking link of one of the requester's own personal calendars; null
        for anyone else's (a delegate shouldn't hand out the owner's link) and for team
        calendars. Needs `request` in the serializer context."""
        request = self.context.get("request")
        base = (settings.FRONTEND_BASE_URL or "").rstrip("/")
        if (
            not base
            or request is None
            or calendar.kind != CalendarKind.PERSONAL.value
            or calendar.owner_id != request.user.id
        ):
            return None
        return f"{base}/meet/{calendar.owner.public_id}?calendar={calendar.public_id}"

    def get_owner(self, calendar):
        """Who a personal calendar belongs to (null for a team's), so someone lent a
        calendar can tell it from their own."""
        if calendar.owner is None:
            return None
        return {"id": calendar.owner.public_id, "name": calendar.owner.name}

    class Meta:
        model = Calendar
        fields = [
            "id",
            "name",
            "kind",
            "workspace",
            "owner",
            "booking_url",
            "timezone",
            "language",
            "buffer_before_minutes",
            "buffer_after_minutes",
            "is_default",
            "is_restricted",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class CalendarCreateSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=100,
        error_messages={"required": MessageBag.FIELD_IS_REQUIRED.format(field="name")},
    )
    kind = serializers.ChoiceField(choices=CalendarKind.options(), default=CalendarKind.PERSONAL.value)
    workspace = serializers.CharField(required=False, allow_blank=False, help_text="Workspace slug, for team calendars")
    timezone = serializers.CharField(max_length=100, default="UTC", validators=[_validate_timezone])
    language = serializers.ChoiceField(choices=CalendarLanguage.options(), default=CalendarLanguage.EN.value)
    buffer_before_minutes = _buffer_field(default=0)
    buffer_after_minutes = _buffer_field(default=0)
    is_default = serializers.BooleanField(default=False)

    def validate(self, attrs):
        if attrs["kind"] == CalendarKind.TEAM.value and not attrs.get("workspace"):
            raise serializers.ValidationError(
                {"workspace": MessageBag.FIELD_IS_REQUIRED.format(field="workspace")}
            )
        if attrs["kind"] == CalendarKind.PERSONAL.value and attrs.get("workspace"):
            raise serializers.ValidationError(
                {"workspace": MessageBag.DATA_IS_INVALID.format(data="workspace")}
            )
        return attrs


class CalendarUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100, required=False)
    timezone = serializers.CharField(max_length=100, required=False, validators=[_validate_timezone])
    language = serializers.ChoiceField(choices=CalendarLanguage.options(), required=False)
    buffer_before_minutes = _buffer_field(required=False)
    buffer_after_minutes = _buffer_field(required=False)
    is_restricted = serializers.BooleanField(required=False)
    is_default = serializers.BooleanField(required=False)


class CalendarMemberSerializer(serializers.ModelSerializer):
    user_id = serializers.CharField(source="user.public_id", read_only=True)
    name = serializers.CharField(source="user.name", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = CalendarMember
        fields = ["user_id", "name", "email", "level"]
        read_only_fields = fields


class CalendarMemberWriteSerializer(serializers.Serializer):
    user_id = serializers.CharField(
        error_messages={"required": MessageBag.FIELD_IS_REQUIRED.format(field="user_id")}
    )
    level = serializers.ChoiceField(choices=CalendarAccessLevel.options())
