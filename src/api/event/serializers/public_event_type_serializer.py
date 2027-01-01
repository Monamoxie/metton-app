from rest_framework import serializers

from event.models import EventType


class PublicEventTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = EventType
        fields = ["id", "name", "duration_minutes", "description"]
