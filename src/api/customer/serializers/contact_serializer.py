from rest_framework import serializers


class ContactSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    name = serializers.CharField()
    phone = serializers.CharField()
    company = serializers.CharField()
    tags = serializers.SerializerMethodField()
    booking_count = serializers.IntegerField()
    cancelled_count = serializers.IntegerField()
    upcoming_count = serializers.IntegerField()
    last_booking_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()

    def get_tags(self, contact) -> list[str]:
        return sorted((tag.name for tag in contact.tags.all()), key=str.lower)
