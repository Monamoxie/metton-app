from rest_framework import serializers


class ReviewSubmitSerializer(serializers.Serializer):
    rating = serializers.IntegerField(min_value=1, max_value=5)
    text = serializers.CharField(max_length=1000, allow_blank=True, required=False, default="")
    author_name = serializers.CharField(max_length=60, allow_blank=True, required=False, default="")
