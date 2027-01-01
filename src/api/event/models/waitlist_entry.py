import uuid

from django.db import models
from django.db.models import Q

from core import settings


class WaitlistEntry(models.Model):
    """A guest who wanted a day that was full, to be emailed if a time on it frees up."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="waitlist_entries"
    )
    # None = the host's default hours, as when booking without a calendar link
    calendar = models.ForeignKey(
        "event.Calendar", null=True, blank=True, on_delete=models.CASCADE, related_name="waitlist"
    )
    email = models.EmailField()
    # The day as the guest saw it, in `timezone`
    date = models.DateField()
    timezone = models.CharField(max_length=100)
    duration = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    # Each entry is told once; None means still waiting
    notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "event_waitlist"
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["host", "email", "date"],
                condition=Q(notified_at__isnull=True),
                name="waitlist_once_per_guest_and_day",
            )
        ]
