from django.db import models

from core import settings


class AuditLogImmutableError(Exception):
    """Audit entries are written once and never changed or deleted one by one."""


class AuditLog(models.Model):
    """One thing that happened in a workspace, and who did it. Append-only: the actor's
    email and the target's label are copied in, so an entry still reads correctly after
    that person or calendar is gone."""

    workspace = models.ForeignKey(
        "workspace.Workspace", on_delete=models.CASCADE, related_name="audit_logs"
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+"
    )
    actor_email = models.CharField(max_length=254, blank=True)
    action = models.CharField(max_length=64)
    target_type = models.CharField(max_length=32, blank=True)
    target_id = models.CharField(max_length=64, blank=True)
    target_label = models.CharField(max_length=190, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "workspace_audit_logs"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["workspace", "-id"], name="audit_workspace_id_idx"),
            models.Index(fields=["workspace", "action"], name="audit_workspace_action_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.pk is not None:
            raise AuditLogImmutableError()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AuditLogImmutableError()

    def __str__(self):
        return f"{self.action} by {self.actor_email or 'system'}"
