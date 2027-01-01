from rest_framework import serializers


class TimelineItemSerializer(serializers.Serializer):
    """One line of a guest's history. Which fields are present depends on `type`."""

    type = serializers.ChoiceField(choices=["booking", "note", "file"])
    id = serializers.UUIDField()
    at = serializers.DateTimeField()
    title = serializers.CharField(required=False)
    status = serializers.CharField(required=False)
    calendar = serializers.CharField(required=False)
    note = serializers.CharField(required=False)
    is_recurring = serializers.BooleanField(required=False)
    no_show = serializers.BooleanField(required=False)
    body = serializers.CharField(required=False)
    name = serializers.CharField(required=False)
    size = serializers.IntegerField(required=False)

    def to_representation(self, item):
        # Only the fields this kind of item has
        return {
            name: field.to_representation(item[name])
            for name, field in self.fields.items()
            if name in item
        }
