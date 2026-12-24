import uuid

from django.db import models

from core import settings


class CalendarBlock(models.Model):
    """A stretch of time an owner or admin has blocked on a team calendar, for everyone who
    can see that calendar: nobody can be booked during it, and it shows on their calendars.
    Stored as UTC instants, so it means the same moment for everyone."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    calendar = models.ForeignKey("event.Calendar", on_delete=models.CASCADE, related_name="blocks")
    title = models.CharField(max_length=100)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_calendar_blocks"
        ordering = ["start_at"]

    def __str__(self):
        return f"{self.title} on {self.calendar}"
