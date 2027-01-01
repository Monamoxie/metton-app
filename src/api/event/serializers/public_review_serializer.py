from rest_framework import serializers


class PublicReviewSerializer(serializers.Serializer):
    """What a visitor sees. No email, and nothing that identifies the booking."""

    rating = serializers.IntegerField()
    text = serializers.CharField()
    author_name = serializers.CharField()
    created_at = serializers.DateTimeField()
