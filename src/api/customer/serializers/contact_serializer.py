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
    no_show_count = serializers.IntegerField()
    no_show_rate = serializers.SerializerMethodField()
    last_booking_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()

    def get_tags(self, contact) -> list[str]:
        return sorted((tag.name for tag in contact.tags.all()), key=str.lower)

    def get_no_show_rate(self, contact) -> int | None:
        if not contact.attended_or_missed_count:
            return None
        return round(100 * contact.no_show_count / contact.attended_or_missed_count)
