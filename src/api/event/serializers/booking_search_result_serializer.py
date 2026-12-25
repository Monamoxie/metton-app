from rest_framework import serializers

from event.enums import BookingStatus
from event.services import BookingDeliveryService, BookingInviteService


class BookingSearchResultSerializer(serializers.Serializer):
    """One booking found by the search, with the calendar it sits on. For a repeating
    booking, start and end describe its first date (see Event.start_at)."""

    id = serializers.UUIDField()
    title = serializers.CharField(allow_blank=True)
    note = serializers.CharField(allow_blank=True)
    start = serializers.DateTimeField(source="start_at")
    end = serializers.DateTimeField(source="end_at")
    timezone = serializers.CharField()
    status = serializers.ChoiceField(choices=BookingStatus.options())
    is_recurring = serializers.SerializerMethodField()
    attendees = serializers.SerializerMethodField()
    undeliverable_emails = serializers.SerializerMethodField()
    host = serializers.CharField(source="user.name")
    calendar = serializers.SerializerMethodField()

    def get_is_recurring(self, booking) -> bool:
        return bool(booking.frequency)

    def get_attendees(self, booking):
        return BookingInviteService.guest_emails(booking)

    def get_undeliverable_emails(self, booking):
        return BookingDeliveryService.addresses(booking)

    def get_calendar(self, booking) -> dict:
        calendar = booking.calendar
        return {
            "id": str(calendar.public_id),
            "name": calendar.name,
            "kind": calendar.kind,
            "workspace": calendar.workspace.slug if calendar.workspace else None,
        }
