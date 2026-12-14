from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers

from core.message_bag import MessageBag
from event.enums import CalendarKind
from event.models import Calendar


def _validate_timezone(value: str) -> str:
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError):
        raise serializers.ValidationError(MessageBag.DATA_IS_INVALID.format(data="timezone"))
    return value


class CalendarSerializer(serializers.ModelSerializer):
    """What the API returns for a calendar. `workspace` is the workspace slug, or null."""

    id = serializers.UUIDField(source="public_id", read_only=True)
    workspace = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = Calendar
        fields = ["id", "name", "kind", "workspace", "timezone", "is_default", "created_at", "updated_at"]
        read_only_fields = fields


class CalendarCreateSerializer(serializers.Serializer):
    name = serializers.CharField(
        max_length=100,
        error_messages={"required": MessageBag.FIELD_IS_REQUIRED.format(field="name")},
    )
    kind = serializers.ChoiceField(choices=CalendarKind.options(), default=CalendarKind.PERSONAL.value)
    workspace = serializers.CharField(required=False, allow_blank=False, help_text="Workspace slug, for team calendars")
    timezone = serializers.CharField(max_length=100, default="UTC", validators=[_validate_timezone])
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
    is_default = serializers.BooleanField(required=False)
