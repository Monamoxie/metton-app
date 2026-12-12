from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from rest_framework import serializers


class BookingRescheduleSerializer(serializers.Serializer):
    """The new time for a booking, in the same shape the guest used to book it."""

    start_date = serializers.DateField()
    start_time = serializers.TimeField()
    end_date = serializers.DateField()
    end_time = serializers.TimeField()
    user_timezone = serializers.CharField()

    def validate_user_timezone(self, value):
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError):
            raise serializers.ValidationError("Unknown timezone.")
        return value

    def validate(self, attrs):
        start = (attrs["start_date"], attrs["start_time"])
        end = (attrs["end_date"], attrs["end_time"])
        if start >= end:
            raise serializers.ValidationError(
                {"end_time": "The booking must end after it starts."}
            )
        return attrs
