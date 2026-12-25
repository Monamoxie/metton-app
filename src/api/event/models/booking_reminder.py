import uuid

from django.db import models


class BookingReminder(models.Model):
    """A reminder email that has gone out for one occurrence of a booking. A repeating
    booking has a row per occurrence. The unique pair is what stops anyone getting the same
    reminder twice, however often or from however many workers the check runs."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey("event.Event", on_delete=models.CASCADE, related_name="reminders")
    occurrence_start = models.DateTimeField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_booking_reminders"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "occurrence_start"], name="one_reminder_per_occurrence"
            )
        ]

    def __str__(self):
        return f"Reminder for {self.event_id} at {self.occurrence_start:%Y-%m-%d %H:%M}"
