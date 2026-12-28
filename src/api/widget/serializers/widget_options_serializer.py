from rest_framework import serializers

from widget.defaults import DEFAULT_OPTIONS
from widget.enums import WidgetFont, WidgetMode, WidgetTheme



class WidgetOptionsSerializer(serializers.Serializer):
    """The look and behaviour of one widget. Every field has a default, so a host who
    changes nothing still gets a working widget."""

    mode = serializers.ChoiceField(choices=WidgetMode.values, default=DEFAULT_OPTIONS["mode"])
    theme = serializers.ChoiceField(choices=WidgetTheme.values, default=DEFAULT_OPTIONS["theme"])
    color = serializers.RegexField(r"^#[0-9a-fA-F]{6}$", default=DEFAULT_OPTIONS["color"])
    radius = serializers.IntegerField(min_value=0, max_value=24, default=DEFAULT_OPTIONS["radius"])
    font = serializers.ChoiceField(choices=WidgetFont.values, default=DEFAULT_OPTIONS["font"])
    button_text = serializers.CharField(max_length=40, default=DEFAULT_OPTIONS["button_text"])
    duration = serializers.IntegerField(min_value=15, max_value=240, default=DEFAULT_OPTIONS["duration"])
    calendar = serializers.UUIDField(required=False, allow_null=True)

    def to_internal_value(self, data):
        values = super().to_internal_value(data)
        values["calendar"] = str(values["calendar"]) if values.get("calendar") else ""
        return values
