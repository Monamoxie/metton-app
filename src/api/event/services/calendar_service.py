from datetime import date, datetime, time, timedelta
from typing import List

import pytz

from event.exceptions import ScheduleNotFoundError
from event.models import ScheduleOverride, ScheduleWeeklyHours
from event.services.availability_service import AvailabilityService
from event.services.booking_occurrence_service import BookingOccurrenceService
from event.services.booking_delivery_service import BookingDeliveryService
from event.services.booking_invite_service import BookingInviteService
from event.services.schedule_service import ScheduleService
from identity.models.user import User


class CalendarService:
    """What a host's own dashboard calendar shows for a date range: every occurrence of
    their bookings, plus the days their schedule marks as unavailable. All times are UTC;
    the browser renders them in the viewer's local time."""

    MAX_RANGE_DAYS = 366

    @staticmethod
    def get_bookings(user: User, start_date: date, end_date: date, calendar=None) -> List[dict]:
        # Widen by a day each side: occurrence dates are in each booking's own timezone,
        # which can sit a day either side of the viewer's once converted
        range_start = start_date - timedelta(days=1)
        range_end = end_date + timedelta(days=1)

        occurrences = []
        for booking in AvailabilityService.public_bookings_in_range(
            user, range_start, range_end, include_pending=True, calendar=calendar
        ):
            repeat_days = BookingInviteService.recurring_days(booking)
            is_recurring = bool(repeat_days)
            for occurrence in BookingOccurrenceService.occurrences_in_utc(
                booking.start_date,
                booking.start_time,
                booking.end_date,
                booking.end_time,
                booking.timezone,
                booking.frequency,
                booking.end_recur,
                range_start=range_start,
                range_end=range_end,
            ):
                occurrences.append(
                    {
                        "id": f"{booking.id}_{occurrence['start']:%Y%m%dT%H%M}",
                        "booking_id": booking.id,
                        "title": booking.title,
                        "start": occurrence["start"],
                        "end": occurrence["end"],
                        "attendees": BookingInviteService.guest_emails(booking),
                        "undeliverable_emails": BookingDeliveryService.addresses(booking),
                        "note": booking.note,
                        "timezone": booking.timezone,
                        "is_recurring": is_recurring,
                        "repeat_days": repeat_days,
                        "repeat_until": booking.end_recur if is_recurring else None,
                        "status": booking.status,
                        "skip_thank_you": booking.skip_thank_you,
                        "no_show": booking.no_show,
                    }
                )

        return sorted(occurrences, key=lambda occurrence: occurrence["start"])

    @classmethod
    def get_upcoming(
        cls, user: User, limit: int = 10, now: datetime = None, calendar=None
    ) -> List[dict]:
        """The host's next bookings in date order: one entry per booking, its next
        occurrence that hasn't ended yet. Built on get_bookings so it can't disagree with
        what the calendar shows."""
        now = now or datetime.now(pytz.UTC)
        today = now.date()
        next_occurrence = {}
        # get_bookings is sorted by start, so the first sighting of a booking is its next one
        for occurrence in cls.get_bookings(
            user, today, today + timedelta(days=cls.MAX_RANGE_DAYS), calendar=calendar
        ):
            if occurrence["end"] <= now:
                continue
            next_occurrence.setdefault(occurrence["booking_id"], occurrence)

        return list(next_occurrence.values())[:limit]

    @staticmethod
    def _schedule(user: User, calendar=None):
        if calendar is not None:
            return ScheduleService.get_for_calendar(calendar)
        return ScheduleService.get_default_for_user(user)

    @staticmethod
    def get_unavailable(user: User, start_date: date, end_date: date, calendar=None) -> List[dict]:
        """Whole days blocked by the overrides of the schedule (the calendar's, else the
        user's default), as UTC ranges covering that day in the schedule's own timezone."""
        try:
            schedule = CalendarService._schedule(user, calendar)
        except ScheduleNotFoundError:
            return []

        tz = pytz.timezone(schedule.timezone)
        overrides = ScheduleOverride.objects.filter(
            schedule=schedule,
            is_unavailable=True,
            date__range=(start_date - timedelta(days=1), end_date + timedelta(days=1)),
        ).order_by("date")

        return [
            {
                "date": override.date,
                "start": tz.localize(datetime.combine(override.date, time.min)).astimezone(
                    pytz.UTC
                ),
                "end": tz.localize(
                    datetime.combine(override.date + timedelta(days=1), time.min)
                ).astimezone(pytz.UTC),
            }
            for override in overrides
        ]

    @staticmethod
    def get_working_hours(user: User, start_date: date, end_date: date, calendar=None) -> List[dict]:
        """The windows the schedule (the calendar's, else the user's default) is open for
        bookings, as UTC ranges: the weekly
        pattern, with date overrides applied (blocked days drop out, custom hours replace
        the weekly ones). Same rules the booking page uses to offer slots."""
        try:
            schedule = CalendarService._schedule(user, calendar)
        except ScheduleNotFoundError:
            return []

        tz = pytz.timezone(schedule.timezone)
        first_day = start_date - timedelta(days=1)
        last_day = end_date + timedelta(days=1)

        overrides = {
            override.date: override
            for override in ScheduleOverride.objects.filter(
                schedule=schedule, date__range=(first_day, last_day)
            )
        }
        weekly_hours_by_day: dict = {}
        for entry in ScheduleWeeklyHours.objects.filter(schedule=schedule):
            weekly_hours_by_day.setdefault(entry.day_of_week, []).append(
                (entry.start_time, entry.end_time)
            )

        windows = []
        current = first_day
        while current <= last_day:
            for start_time, end_time in AvailabilityService._windows_for_date(
                current, overrides, weekly_hours_by_day
            ):
                windows.append(
                    {
                        "date": current,
                        "start": tz.localize(datetime.combine(current, start_time)).astimezone(
                            pytz.UTC
                        ),
                        "end": tz.localize(datetime.combine(current, end_time)).astimezone(
                            pytz.UTC
                        ),
                    }
                )
            current += timedelta(days=1)

        return sorted(windows, key=lambda window: window["start"])
