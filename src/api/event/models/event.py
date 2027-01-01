from django.db import models
import uuid
from django.contrib.auth import get_user_model
from event.enums import BookingStatus, EventTypes
from core import settings
from event.timezones import local_to_utc


class Event(models.Model):

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    # The calendar this booking sits on; the host's default one unless said otherwise.
    # RESTRICT: a calendar that still holds bookings can't be deleted from under them, but
    # deleting the whole user (who owns both) still works.
    calendar = models.ForeignKey(
        "event.Calendar", on_delete=models.RESTRICT, related_name="bookings"
    )
    title = models.CharField("title", blank=True, max_length=100)
    # The kind of meeting the guest picked, if the host offers them
    event_type = models.ForeignKey(
        "event.EventType",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="bookings",
    )
    start_date = models.DateField("start_date", blank=False)
    start_time = models.TimeField("start_time", blank=False)
    end_date = models.DateField("end_date", blank=True)
    end_time = models.TimeField("end_time", blank=True)
    frequency = models.CharField("frequency", blank=True, max_length=100)
    type = models.CharField(
        choices=EventTypes.options(), default=EventTypes.PUBLIC.value, max_length=2
    )
    status = models.CharField(
        choices=BookingStatus.options(),
        default=BookingStatus.CONFIRMED.value,
        max_length=10,
    )
    # Counts reschedules and cancellations. Goes into the calendar invite as SEQUENCE, so
    # calendar apps replace the old invite instead of adding a second one.
    revision = models.PositiveIntegerField(default=0)
    note = models.TextField("note", blank=True, max_length=250)
    timezone = models.CharField("timezone", blank=True, max_length=100)
    attendees = models.TextField("attendee_emails", blank=True)
    # Guest addresses the mail server refused outright, so they never got our emails.
    # Comma separated, like attendees; the host is told once per address.
    undeliverable_emails = models.TextField(blank=True, default="")
    # true = the host turned the thank-you email off for this booking (all of a repeating one)
    skip_thank_you = models.BooleanField(default=False)
    # The guest did not turn up. A flag rather than a status: the booking did happen as far
    # as the calendar is concerned, and stays confirmed
    no_show = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    end_recur = models.DateField("end_recur", blank=True, null=True)

    # The same start and end as UTC instants, kept in step with the local fields above on
    # every save. Repeating bookings still expand from the local fields (so "every Monday
    # 10:00" survives daylight saving); these give the database real moments to filter and
    # sort on. For a repeating booking they describe its first stated date.
    start_at = models.DateTimeField(editable=False)
    end_at = models.DateTimeField(editable=False)

    class Meta:
        db_table = "dashboard_event"
        indexes = [
            models.Index(fields=["user", "start_at"], name="event_user_start_at_idx"),
            models.Index(fields=["calendar", "start_at"], name="event_calendar_start_at_idx"),
        ]

    def save(self, *args, **kwargs):
        if self.calendar_id is None:
            from event.models.calendar import Calendar

            self.calendar = Calendar.objects.default_for(self.user)
        self.start_at = local_to_utc(self.start_date, self.start_time, self.timezone)
        self.end_at = local_to_utc(
            self.end_date or self.start_date, self.end_time or self.start_time, self.timezone
        )
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            kwargs["update_fields"] = {*update_fields, "start_at", "end_at", "calendar"}
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.user.name} - {self.title} - {str(self.start_date)} : {str(self.start_time)} - {str(self.end_date)} : {str(self.end_time)} "

    def get_user_model(self):
        return get_user_model()
