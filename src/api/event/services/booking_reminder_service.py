import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from event.enums import BookingStatus, EventTypes
from event.models import BookingReminder, Event
from event.services.booking_occurrence_service import BookingOccurrenceService

logger = logging.getLogger(__name__)


class BookingReminderService:
    """Finds the bookings starting within REMINDER_LEAD_HOURS and sends each one reminder,
    to the guest and to the host. Meant to run every few minutes."""

    @staticmethod
    def lead_time() -> timedelta:
        return timedelta(hours=settings.REMINDER_LEAD_HOURS)

    @classmethod
    def due(cls, now=None) -> list:
        """[(event, start, end)]: each confirmed occurrence starting in the next lead time
        that has not been reminded yet. A booking made inside that window is skipped: its
        confirmation email was the reminder."""
        now = now or timezone.now()
        horizon = now + cls.lead_time()
        today = now.date()

        # Cheap filter in the database first. For a repeating booking start_at is its first
        # stated date, so "starts before the horizon" and "has not finished repeating" are
        # safe to ask of it.
        candidates = (
            Event.objects.filter(
                status=BookingStatus.CONFIRMED.value,
                type=EventTypes.PUBLIC.value,
                start_at__lte=horizon,
            )
            .exclude(frequency="", start_at__lt=now)
            .exclude(frequency__gt="", end_recur__lt=today - timedelta(days=1))
            .select_related("user")
        )

        due = []
        for event in candidates:
            # A day either side covers every timezone offset between the booking's own
            # calendar dates and UTC
            for occurrence in BookingOccurrenceService.occurrences_in_utc(
                event.start_date,
                event.start_time,
                event.end_date,
                event.end_time,
                event.timezone,
                event.frequency,
                event.end_recur,
                range_start=today - timedelta(days=1),
                range_end=horizon.date() + timedelta(days=1),
            ):
                start = occurrence["start"]
                if not (now < start <= horizon):
                    continue
                if event.created_at > start - cls.lead_time():
                    continue
                due.append((event, start, occurrence["end"]))
        return due

    @classmethod
    def send_due(cls, now=None) -> int:
        """Send every reminder that is due. Returns how many went out."""
        from event.utils import send_booking_reminder_emails

        sent = 0
        for event, start, end in cls.due(now):
            try:
                with transaction.atomic():
                    reminder = BookingReminder.objects.create(
                        event=event, occurrence_start=start, kind=BookingReminder.Kind.REMINDER
                    )
            except IntegrityError:
                continue  # already reminded, possibly by another worker a moment ago

            if send_booking_reminder_emails(event, start, end):
                sent += 1
            else:
                # Not queued, so forget it and let the next run try again
                reminder.delete()
        return sent
