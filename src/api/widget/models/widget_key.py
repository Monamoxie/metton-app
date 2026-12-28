import uuid

from django.db import models

from core import settings


class WidgetKey(models.Model):
    """What a host pastes into their website to show the booking form. It is public by
    nature (it sits in the page's HTML), so it only names the host; the list of approved
    websites is what stops anyone else from using it. `options` holds the look of the
    widget, so the host can change it in the dashboard without touching the snippet."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="widget_keys"
    )
    name = models.CharField(max_length=80)
    key = models.CharField(max_length=60, unique=True)
    allowed_origins = models.JSONField(default=list, blank=True)
    options = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "widget_keys"
        ordering = ["-created_at"]

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None

    def __str__(self):
        return f"{self.name} ({self.key[:8]}...)"
