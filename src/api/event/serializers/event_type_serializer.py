from rest_framework import serializers

from core import settings
from event.models import EventType


class EventTypeSerializer(serializers.ModelSerializer):
    """For the host: includes the link to hand out."""

    booking_url = serializers.SerializerMethodField()

    def get_booking_url(self, event_type) -> str:
        base = (settings.FRONTEND_BASE_URL or "").rstrip("/")
        return f"{base}/meet/{event_type.user.public_id}?type={event_type.id}"

    class Meta:
        model = EventType
        fields = ["id", "name", "duration_minutes", "description", "is_active", "booking_url"]
