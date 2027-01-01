from rest_framework import serializers

from event.enums import BookingStatus


class CalendarBookingSerializer(serializers.Serializer):
    """One occurrence of a booking. Repeating bookings appear once per occurrence, all
    sharing the same booking_id."""

    id = serializers.CharField()
    booking_id = serializers.UUIDField()
    title = serializers.CharField(allow_blank=True)
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()
    attendees = serializers.ListField(child=serializers.EmailField())
    undeliverable_emails = serializers.ListField(child=serializers.CharField())
    note = serializers.CharField(allow_blank=True)
    timezone = serializers.CharField()
    is_recurring = serializers.BooleanField()
    repeat_days = serializers.ListField(child=serializers.IntegerField())  # Sun=0
    repeat_until = serializers.DateField(allow_null=True)
    status = serializers.ChoiceField(choices=BookingStatus.options())
    skip_thank_you = serializers.BooleanField()
    no_show = serializers.BooleanField()
