import uuid

from django.db import models

from core import settings
from calendar_sync.enums import CalendarProvider


class CalendarConnection(models.Model):
    """A user's link to an outside calendar account (Google for now). Tokens are stored
    encrypted: they let us read and write the person's calendar, so a database leak must
    not hand them out."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="calendar_connections"
    )
    provider = models.CharField(max_length=20, choices=CalendarProvider.choices)
    account_email = models.EmailField()
    encrypted_access_token = models.TextField()
    encrypted_refresh_token = models.TextField(blank=True, default="")
    access_token_expires_at = models.DateTimeField()
    scopes = models.TextField(blank=True, default="")
    connected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "calendar_sync_connections"
        constraints = [
            models.UniqueConstraint(fields=["user", "provider"], name="one_connection_per_provider")
        ]

    def __str__(self):
        return f"{self.provider} {self.account_email} for {self.user_id}"
