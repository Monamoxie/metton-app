from rest_framework import serializers


class ManagedBookingSerializer(serializers.Serializer):
    """A booking as its guest sees it on the manage page (times in UTC)."""

    id = serializers.UUIDField()
    title = serializers.CharField(allow_blank=True)
    status = serializers.CharField()
    host_name = serializers.CharField()
    host_public_id = serializers.CharField()
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    timezone = serializers.CharField()
    note = serializers.CharField(allow_blank=True)
    is_recurring = serializers.BooleanField()
    can_cancel = serializers.BooleanField()
    can_reschedule = serializers.BooleanField()
