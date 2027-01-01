import logging
from datetime import date, timedelta
from typing import Optional
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from event.exceptions import ScheduleNotFoundError, WaitlistFullError, WaitlistNotNeededError
from event.models import Calendar, Event, Schedule, WaitlistEntry
from event.services.availability_service import AvailabilityService
from event.services.booking_invite_service import BookingInviteService
from event.services.booking_occurrence_service import BookingOccurrenceService
from event.services.schedule_service import ScheduleService
from identity.models.user import User

logger = logging.getLogger(__name__)


class WaitlistService:
    MAX_WAITING_PER_DAY = 50
    # How far ahead a cancelled repeating booking is looked at
    LOOK_AHEAD_DAYS = 366

    @staticmethod
    def _schedule(host: User, calendar: Optional[Calendar]) -> Schedule:
        if calendar is not None:
            return ScheduleService.get_for_calendar(calendar)
        return ScheduleService.get_default_for_user(host)

    @staticmethod
    def slots_on(
        schedule: Schedule, day: date, timezone_name: str, duration: int, ignore_bookings=False
    ) -> list:
        """The bookable times that fall on `day` for someone in that timezone. The host's
        day can sit a day either side of the guest's, so three are looked at."""
        zone = ZoneInfo(timezone_name)
        slots = AvailabilityService.get_available_slots(
            schedule,
            day - timedelta(days=1),
            day + timedelta(days=1),
            duration,
            ignore_bookings=ignore_bookings,
        )
        return [slot for slot in slots if slot["start"].astimezone(zone).date() == day]

    @classmethod
    def join(
        cls, host: User, email: str, day: date, timezone_name: str, duration: int, calendar=None
    ) -> WaitlistEntry:
        """Put a guest on the list for a full day. Joining twice is the same as once."""
        try:
            schedule = cls._schedule(host, calendar)
        except ScheduleNotFoundError:
            raise WaitlistNotNeededError()

        # Full = nothing free, yet there would be something if nobody had booked
        if cls.slots_on(schedule, day, timezone_name, duration) or not cls.slots_on(
            schedule, day, timezone_name, duration, ignore_bookings=True
        ):
            raise WaitlistNotNeededError()

        with transaction.atomic():
            User.objects.select_for_update().get(pk=host.pk)
            waiting = WaitlistEntry.objects.filter(host=host, date=day, notified_at__isnull=True)
            email = email.lower()
            existing = waiting.filter(email=email).first()
            if existing:
                return existing
            if waiting.count() >= cls.MAX_WAITING_PER_DAY:
                raise WaitlistFullError()
            return WaitlistEntry.objects.create(
                host=host,
                calendar=calendar,
                email=email,
                date=day,
                timezone=timezone_name,
                duration=duration,
            )

    @classmethod
    def notify_freed(cls, booking: Event) -> int:
        """After a cancellation: for each day it freed, email the person who has waited
        longest and can now be fitted in. Returns how many were told."""
        from event.utils import send_waitlist_opening_email

        today = timezone.now().date()
        freed = BookingOccurrenceService.occurrences_in_utc(
            booking.start_date,
            booking.start_time,
            booking.end_date,
            booking.end_time,
            booking.timezone,
            booking.frequency,
            booking.end_recur,
            range_start=today - timedelta(days=1),
            range_end=today + timedelta(days=cls.LOOK_AHEAD_DAYS),
        )
        waiting = WaitlistEntry.objects.filter(
            host=booking.user, notified_at__isnull=True, date__gte=today - timedelta(days=1)
        ).select_related("host", "calendar")

        told_days = set()
        for entry in waiting:
            zone = ZoneInfo(entry.timezone)
            if entry.date in told_days or not any(
                slot["start"].astimezone(zone).date() == entry.date for slot in freed
            ):
                continue
            try:
                schedule = cls._schedule(entry.host, entry.calendar)
            except ScheduleNotFoundError:
                continue
            if not cls.slots_on(schedule, entry.date, entry.timezone, entry.duration):
                continue

            # Claimed with an update, so two cancellations at once can't email twice
            claimed = WaitlistEntry.objects.filter(pk=entry.pk, notified_at__isnull=True).update(
                notified_at=timezone.now()
            )
            if not claimed:
                continue
            if send_waitlist_opening_email(entry):
                told_days.add(entry.date)
            else:
                WaitlistEntry.objects.filter(pk=entry.pk).update(notified_at=None)
        return len(told_days)

    @staticmethod
    def remove_booked(booking: Event) -> None:
        """Someone who has booked the day is no longer waiting for it."""
        emails = [email.lower() for email in BookingInviteService.guest_emails(booking)]
        for entry in WaitlistEntry.objects.filter(
            host=booking.user, email__in=emails, notified_at__isnull=True
        ):
            if booking.start_at.astimezone(ZoneInfo(entry.timezone)).date() == entry.date:
                entry.delete()
