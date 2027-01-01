from rest_framework import serializers


class ContactWriteSerializer(serializers.Serializer):
    """A host's edits. The email is only read when adding: it is how bookings find the guest."""

    email = serializers.EmailField()
    name = serializers.CharField(max_length=100, allow_blank=True, required=False)
    phone = serializers.CharField(max_length=30, allow_blank=True, required=False)
    company = serializers.CharField(max_length=100, allow_blank=True, required=False)
    tags = serializers.ListField(
        child=serializers.CharField(max_length=30), max_length=20, required=False
    )
