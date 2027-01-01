import uuid

from django.db import models


class BookingReminder(models.Model):
    """A reminder or thank-you email that has gone out for one occurrence of a booking. A repeating
    booking has a row per occurrence. The unique pair is what stops anyone getting the same
    reminder twice, however often or from however many workers the check runs."""

    class Kind(models.TextChoices):
        REMINDER = "reminder", "Reminder before the booking"
        THANK_YOU = "thank_you", "Thank-you after the booking"
        REVIEW_REQUEST = "review", "Request for a review"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.REMINDER)
    event = models.ForeignKey("event.Event", on_delete=models.CASCADE, related_name="reminders")
    occurrence_start = models.DateTimeField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_booking_reminders"
        constraints = [
            models.UniqueConstraint(
                fields=["event", "occurrence_start", "kind"], name="one_email_of_each_kind_per_occurrence"
            )
        ]

    def __str__(self):
        return f"{self.kind} for {self.event_id} at {self.occurrence_start:%Y-%m-%d %H:%M}"
