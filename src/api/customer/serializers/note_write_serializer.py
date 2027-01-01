from rest_framework import serializers


class NoteWriteSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=2000)
