from rest_framework import serializers


class TimeRangeSerializer(serializers.Serializer):
    start = serializers.DateTimeField()
    end = serializers.DateTimeField()

    def to_representation(self, instance):
        start, end = instance
        return super().to_representation({"start": start, "end": end})


class TeamAvailabilityMemberSerializer(serializers.Serializer):
    id = serializers.CharField(source="user.public_id")
    name = serializers.CharField(source="user.name")
    busy = TimeRangeSerializer(many=True)
    working_hours = TimeRangeSerializer(many=True)


class TeamAvailabilitySerializer(serializers.Serializer):
    members = TeamAvailabilityMemberSerializer(many=True)
    all_free = TimeRangeSerializer(many=True)
