from datetime import timedelta

from rest_framework import serializers

from core.message_bag import MessageBag
from event.services.calendar_block_service import CalendarBlockService


class CalendarBlockSerializer(serializers.Serializer):
    """A block as a person sees it on their calendar: what it is called, which team
    calendar set it, and when. Works on the dicts `CalendarBlockService.for_user` returns."""

    id = serializers.UUIDField()
    title = serializers.CharField()
    calendar = serializers.CharField()
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()


class CalendarBlockListSerializer(serializers.Serializer):
    """A block as listed on the team calendar itself (from the model)."""

    id = serializers.UUIDField()
    title = serializers.CharField()
    start = serializers.DateTimeField(source="start_at")
    end = serializers.DateTimeField(source="end_at")


class CalendarBlockWriteSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=100)
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["end"] <= attrs["start"]:
            raise serializers.ValidationError(
                {"end": [MessageBag.CALENDAR_BLOCK_END_BEFORE_START]}
            )
        if attrs["end"] - attrs["start"] > timedelta(days=CalendarBlockService.MAX_BLOCK_DAYS):
            raise serializers.ValidationError(
                {
                    "end": [
                        MessageBag.CALENDAR_BLOCK_TOO_LONG.format(
                            days=CalendarBlockService.MAX_BLOCK_DAYS
                        )
                    ]
                }
            )
        return attrs
