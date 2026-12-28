from rest_framework import serializers

from widget.exceptions import InvalidOriginError
from widget.defaults import DEFAULT_OPTIONS
from widget.serializers.widget_options_serializer import WidgetOptionsSerializer
from widget.services.widget_origin_service import WidgetOriginService

MAX_ORIGINS = 20


class WidgetKeySerializer(serializers.Serializer):
    """What the dashboard shows for one key."""

    id = serializers.UUIDField()
    name = serializers.CharField()
    key = serializers.CharField()
    allowed_origins = serializers.ListField(child=serializers.CharField())
    options = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField()
    last_used_at = serializers.DateTimeField(allow_null=True)
    revoked_at = serializers.DateTimeField(allow_null=True)

    def get_options(self, widget_key) -> dict:
        return {**DEFAULT_OPTIONS, **(widget_key.options or {})}


class WidgetKeyInputSerializer(serializers.Serializer):
    """What the dashboard sends to create or change a key."""

    name = serializers.CharField(max_length=80)
    allowed_origins = serializers.ListField(
        child=serializers.CharField(), required=False, max_length=MAX_ORIGINS
    )
    options = WidgetOptionsSerializer(required=False)

    def validate_allowed_origins(self, values):
        cleaned = []
        for raw in values:
            try:
                origin = WidgetOriginService.normalize(raw)
            except InvalidOriginError:
                raise serializers.ValidationError(
                    f"'{raw}' is not a valid website address. Use the form https://example.com"
                )
            if origin not in cleaned:
                cleaned.append(origin)
        return cleaned
