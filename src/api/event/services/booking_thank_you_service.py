from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from event.enums import BookingStatus, EventTypes
from event.exceptions import ScheduleNotFoundError
from event.models import BookingReminder, Event
from event.services.booking_occurrence_service import BookingOccurrenceService
from event.services.schedule_service import ScheduleService


class BookingThankYouService:
    """Sends each guest one thank-you email a few minutes after a meeting ends, when the host
    wants it. Three switches decide, and any of them can say no: the host's own setting
    (off until turned on), the booking's schedule, and the booking itself. Runs every few
    minutes, like the reminders."""

    Kind = BookingReminder.Kind

    @staticmethod
    def allowed_for(event: Event) -> bool:
        """Whether this booking should be thanked, whatever the time."""
        if not event.user.thank_you_enabled or event.skip_thank_you or event.no_show:
            return False
        try:
            schedule = ScheduleService.get_for_booking(event)
        except ScheduleNotFoundError:
            return True
        rules = getattr(schedule, "booking_rules", None)
        return rules.send_thank_you if rules else True

    @classmethod
    def due(cls, now=None) -> list:
        """[(event, start, end)] for each confirmed occurrence that ended at least the host's
        wait ago (but not longer ago than THANK_YOU_MAX_AGE_HOURS) and has not been thanked."""
        now = now or timezone.now()
        max_age = timedelta(hours=settings.THANK_YOU_MAX_AGE_HOURS)
        today = now.date()

        candidates = (
            Event.objects.filter(
                status=BookingStatus.CONFIRMED.value,
                type=EventTypes.PUBLIC.value,
                skip_thank_you=False,
                user__thank_you_enabled=True,
                start_at__lte=now,
            )
            .exclude(frequency="", end_at__lt=now - max_age)
            .exclude(frequency__gt="", end_recur__lt=today - timedelta(days=2))
            .select_related("user", "calendar")
        )

        due = []
        for event in candidates:
            if not cls.allowed_for(event):
                continue
            wait = timedelta(minutes=event.user.thank_you_delay_minutes)
            for occurrence in BookingOccurrenceService.occurrences_in_utc(
                event.start_date,
                event.start_time,
                event.end_date,
                event.end_time,
                event.timezone,
                event.frequency,
                event.end_recur,
                # Two days back covers max age plus every timezone offset
                range_start=today - timedelta(days=2),
                range_end=today + timedelta(days=1),
            ):
                end = occurrence["end"]
                if end + wait <= now and end >= now - max_age:
                    due.append((event, occurrence["start"], end))
        return due

    @classmethod
    def send_due(cls, now=None) -> int:
        """Send every thank-you that is due. Returns how many went out."""
        from event.utils import send_booking_thank_you_email

        sent = 0
        for event, start, end in cls.due(now):
            try:
                with transaction.atomic():
                    record = BookingReminder.objects.create(
                        event=event, occurrence_start=start, kind=cls.Kind.THANK_YOU
                    )
            except IntegrityError:
                continue  # already thanked

            if send_booking_thank_you_email(event, start, end):
                sent += 1
            else:
                record.delete()  # not queued, so let the next run try again
        return sent
