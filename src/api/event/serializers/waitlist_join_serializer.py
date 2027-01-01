from zoneinfo import available_timezones

from rest_framework import serializers


class WaitlistJoinSerializer(serializers.Serializer):
    email = serializers.EmailField()
    date = serializers.DateField()
    user_timezone = serializers.CharField()
    duration = serializers.IntegerField(min_value=5, max_value=480)

    def validate_user_timezone(self, value):
        if value not in available_timezones():
            raise serializers.ValidationError("Unknown timezone")
        return value
