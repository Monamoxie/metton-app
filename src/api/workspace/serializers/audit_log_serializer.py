from rest_framework import serializers

from workspace.models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):
    actor = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ["id", "action", "actor", "target_type", "target_id", "target_label", "metadata", "created_at"]
        read_only_fields = fields

    def get_actor(self, entry):
        return {"id": entry.actor.public_id if entry.actor_id else None, "email": entry.actor_email}


class AuditLogQuerySerializer(serializers.Serializer):
    action = serializers.CharField(required=False)
    before = serializers.IntegerField(required=False, min_value=1)
    limit = serializers.IntegerField(required=False, min_value=1, max_value=100, default=50)
