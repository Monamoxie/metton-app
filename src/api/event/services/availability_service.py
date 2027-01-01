from datetime import date as date_cls
from datetime import datetime, time, timedelta
from typing import List, Optional

import pytz
from django.db.models import Q, QuerySet

from event.enums import BookingStatus, EventTypes
from event.models import Event, Schedule, ScheduleOverride, ScheduleWeeklyHours
from event.services.booking_occurrence_service import BookingOccurrenceService
from event.services.calendar_block_service import CalendarBlockService
from event.services.schedule_service import ScheduleService
from identity.models.user import User


class AvailabilityService:
    """Turns a Schedule (weekly hours + date overrides + booking rules) into the actual list
    of bookable start times for a date range. Pure computation, no writes."""

    DEFAULT_MIN_NOTICE_MINUTES = 120
    DEFAULT_MAX_BOOKING_DAYS = 60
    DEFAULT_BUFFER_MINUTES = 0

    @classmethod
    def get_available_slots(
        cls,
        schedule: Schedule,
        start_date: date_cls,
        end_date: date_cls,
        duration_minutes: int,
        ignore_bookings: bool = False,
    ) -> List[dict]:
        """`ignore_bookings` gives the times there would be if nobody had booked anything
        (hours, notice and team blocks still apply), to tell a full day from a closed one."""
        tz = pytz.timezone(schedule.timezone)
        now = datetime.now(tz)

        rules = getattr(schedule, "booking_rules", None)
        min_notice = rules.min_notice_minutes if rules else cls.DEFAULT_MIN_NOTICE_MINUTES
        max_booking_days = rules.max_booking_days if rules else cls.DEFAULT_MAX_BOOKING_DAYS
        settings = ScheduleService.booking_settings(schedule)
        buffer_before = settings.buffer_before_minutes
        buffer_after = settings.buffer_after_minutes
        daily_limit = rules.daily_booking_limit if rules else None
        allow_multiple_per_slot = rules.allow_multiple_per_slot if rules else False

        earliest_bookable = now + timedelta(minutes=min_notice)
        latest_bookable_date = now.date() + timedelta(days=max_booking_days)
        end_date = min(end_date, latest_bookable_date)

        overrides, weekly_hours_by_day = cls._load_hours(schedule, start_date, end_date)

        # Widen the booking lookup by a day on each side: a booking's start_date is stored
        # against *its own* recorded timezone (the booker's, not necessarily the host's), so
        # a booking that looks like it's on the day before/after `start_date`/`end_date` in
        # its own timezone can still land inside this range once converted to the host's.
        existing_bookings = (
            []
            if ignore_bookings
            else cls._existing_bookings_in_utc(
                schedule.user, start_date - timedelta(days=1), end_date + timedelta(days=1)
            )
        )

        # Bucket by the host's own local calendar date — the correct basis for both the
        # daily-limit count and for pairing bookings with the day they'd conflict with.
        bookings_by_host_date: dict = {}
        for booking in existing_bookings:
            host_date = booking["start"].astimezone(tz).date()
            bookings_by_host_date.setdefault(host_date, []).append(booking)

        blocks = cls._team_blocks(schedule.user, start_date, end_date)

        slots = []
        current_date = start_date
        while current_date <= end_date:
            windows = cls._windows_for_date(current_date, overrides, weekly_hours_by_day)

            if windows:
                day_bookings = bookings_by_host_date.get(current_date, [])
                if daily_limit is None or len(day_bookings) < daily_limit:
                    for window_start, window_end in windows:
                        slots.extend(
                            cls._slots_for_window(
                                current_date,
                                window_start,
                                window_end,
                                duration_minutes,
                                tz,
                                earliest_bookable,
                                buffer_before,
                                buffer_after,
                                day_bookings,
                                allow_multiple_per_slot,
                                blocks,
                            )
                        )

            current_date += timedelta(days=1)

        return slots

    @staticmethod
    def _load_hours(schedule: Schedule, start_date: date_cls, end_date: date_cls):
        """(date overrides keyed by date, weekly hours as {day_of_week: [(start, end)]})."""
        overrides = {
            override.date: override
            for override in ScheduleOverride.objects.filter(
                schedule=schedule, date__range=(start_date, end_date)
            )
        }
        weekly_hours_by_day: dict = {}
        for entry in ScheduleWeeklyHours.objects.filter(schedule=schedule):
            weekly_hours_by_day.setdefault(entry.day_of_week, []).append(
                (entry.start_time, entry.end_time)
            )
        return overrides, weekly_hours_by_day

    @classmethod
    def is_within_working_hours(cls, schedule: Schedule, occurrences: List[dict]) -> bool:
        """True if every occurrence ({"start", "end"} in UTC) sits inside one of the
        schedule's working windows on its date, in the schedule's own timezone. A booking
        that runs past midnight, or onto a day with no hours or an unavailable override,
        is outside."""
        if not occurrences:
            return True

        tz = pytz.timezone(schedule.timezone)
        local = [
            (o["start"].astimezone(tz), o["end"].astimezone(tz)) for o in occurrences
        ]
        overrides, weekly_hours_by_day = cls._load_hours(
            schedule, min(s.date() for s, _ in local), max(s.date() for s, _ in local)
        )

        for start, end in local:
            if start.date() != end.date():
                return False
            windows = cls._windows_for_date(start.date(), overrides, weekly_hours_by_day)
            if not any(w_start <= start.time() and end.time() <= w_end for w_start, w_end in windows):
                return False
        return True

    @classmethod
    def has_conflicting_booking(
        cls,
        host: User,
        start_date: date_cls,
        start_time,
        end_date: date_cls,
        end_time,
        timezone_name: str,
        buffer_before_minutes: int = 0,
        buffer_after_minutes: int = 0,
        frequency: str = "",
        end_recur: Optional[date_cls] = None,
        exclude_booking_id=None,
    ) -> bool:
        """True if any occurrence of the candidate booking overlaps any occurrence of the
        host's existing PUBLIC bookings, once both sides are converted to UTC. Mirrors the
        buffer-then-overlap test `_slots_for_window` already applies when deciding which
        slots to show as available."""
        candidates = BookingOccurrenceService.occurrences_in_utc(
            start_date, start_time, end_date, end_time, timezone_name, frequency, end_recur
        )
        if not candidates:
            return False

        last_date = end_recur if end_recur and frequency else end_date
        existing_bookings = cls._existing_bookings_in_utc(
            host,
            start_date - timedelta(days=1),
            last_date + timedelta(days=1),
            exclude_booking_id=exclude_booking_id,
        )

        for candidate in candidates:
            occupied_start = candidate["start"] - timedelta(minutes=buffer_before_minutes)
            occupied_end = candidate["end"] + timedelta(minutes=buffer_after_minutes)
            for booking in existing_bookings:
                if occupied_start < booking["end"] and booking["start"] < occupied_end:
                    return True

        return False

    @staticmethod
    def bookings_clash(
        booking: Event,
        other: Event,
        buffer_before_minutes: int = 0,
        buffer_after_minutes: int = 0,
    ) -> bool:
        """True if any occurrence of `booking`, with its buffers, overlaps any occurrence of
        `other`."""
        booking_times, other_times = (
            BookingOccurrenceService.occurrences_in_utc(
                item.start_date,
                item.start_time,
                item.end_date,
                item.end_time,
                item.timezone,
                item.frequency,
                item.end_recur,
            )
            for item in (booking, other)
        )
        before = timedelta(minutes=buffer_before_minutes)
        after = timedelta(minutes=buffer_after_minutes)
        return any(
            mine["start"] - before < theirs["end"] and theirs["start"] < mine["end"] + after
            for mine in booking_times
            for theirs in other_times
        )

    @staticmethod
    def _team_blocks(user: User, start_date: date_cls, end_date: date_cls) -> List[dict]:
        """Time blocked for this person by a team calendar, over the dates asked for (a day
        either side, since dates are local and blocks are UTC instants)."""
        return CalendarBlockService.for_user(
            user,
            datetime.combine(start_date - timedelta(days=1), time.min, tzinfo=pytz.UTC),
            datetime.combine(end_date + timedelta(days=2), time.min, tzinfo=pytz.UTC),
        )

    @classmethod
    def overlaps_team_block(
        cls,
        host: User,
        start_date: date_cls,
        start_time,
        end_date: date_cls,
        end_time,
        timezone_name: str,
        buffer_before_minutes: int = 0,
        buffer_after_minutes: int = 0,
        frequency: str = "",
        end_recur: Optional[date_cls] = None,
    ) -> bool:
        """True if any occurrence of the candidate booking runs into time that a team
        calendar has blocked for the host. Unlike double-booking, this holds even where the
        host allows several bookings in one slot."""
        candidates = BookingOccurrenceService.occurrences_in_utc(
            start_date, start_time, end_date, end_time, timezone_name, frequency, end_recur
        )
        if not candidates:
            return False

        last_date = end_recur if end_recur and frequency else end_date
        blocks = cls._team_blocks(host, start_date, last_date)
        for candidate in candidates:
            occupied_start = candidate["start"] - timedelta(minutes=buffer_before_minutes)
            occupied_end = candidate["end"] + timedelta(minutes=buffer_after_minutes)
            for block in blocks:
                if occupied_start < block["end"] and block["start"] < occupied_end:
                    return True
        return False

    @staticmethod
    def public_bookings_in_range(
        user: User, start_date, end_date, include_pending: bool = False, calendar=None
    ) -> QuerySet:
        """The user's PUBLIC bookings with an occurrence that may start within [start_date,
        end_date] - one-offs starting in range, plus repeating bookings that started before
        it but are still running. Expand with BookingOccurrenceService for exact dates.
        Declined bookings are never returned; pending ones only when asked, since they
        don't block a slot until the host accepts them. With `calendar`, the bookings sitting
        on that calendar instead, whoever hosts them: the caller has already checked the
        user may see it, and a lent or team calendar holds other people's bookings."""
        statuses = [BookingStatus.CONFIRMED.value]
        if include_pending:
            statuses.append(BookingStatus.PENDING.value)

        # start_at is a UTC instant while the range is local dates, which sit up to 14h either
        # side of UTC: widen by a day each side so nothing is missed. Callers expand the
        # result by exact local date, which trims the extras.
        window_start = datetime.combine(start_date - timedelta(days=1), time.min, tzinfo=pytz.UTC)
        window_end = datetime.combine(end_date + timedelta(days=2), time.min, tzinfo=pytz.UTC)

        bookings = Event.objects.filter(
            Q(start_at__gte=window_start, start_at__lt=window_end)
            | (
                Q(start_date__lte=end_date, end_recur__gte=start_date)
                & ~Q(frequency="")
            ),
            type=EventTypes.PUBLIC.value,
            status__in=statuses,
        )
        if calendar is not None:
            return bookings.filter(calendar=calendar)
        return bookings.filter(user=user)

    @classmethod
    def _existing_bookings_in_utc(
        cls, user: User, start_date, end_date, exclude_booking_id=None
    ) -> List[dict]:
        """Every occurrence of the user's PUBLIC bookings starting within [start_date,
        end_date] (by each booking's own local date)."""
        result = []
        bookings = cls.public_bookings_in_range(user, start_date, end_date)
        if exclude_booking_id is not None:
            # A booking being moved mustn't clash with where it used to be
            bookings = bookings.exclude(pk=exclude_booking_id)
        for booking in bookings:
            result.extend(
                BookingOccurrenceService.occurrences_in_utc(
                    booking.start_date,
                    booking.start_time,
                    booking.end_date,
                    booking.end_time,
                    booking.timezone,
                    booking.frequency,
                    booking.end_recur,
                    range_start=start_date,
                    range_end=end_date,
                )
            )
        return result

    @staticmethod
    def _windows_for_date(current_date, overrides, weekly_hours_by_day):
        override = overrides.get(current_date)
        if override:
            if override.is_unavailable:
                return []
            return [(override.start_time, override.end_time)]

        day_of_week = (current_date.weekday() + 1) % 7  # Python Mon=0 -> ours Sun=0
        return weekly_hours_by_day.get(day_of_week, [])

    @staticmethod
    def _slots_for_window(
        current_date,
        window_start,
        window_end,
        duration_minutes,
        tz,
        earliest_bookable,
        buffer_before,
        buffer_after,
        day_bookings,
        allow_multiple_per_slot,
        blocks=(),
    ) -> List[dict]:
        slots = []
        duration = timedelta(minutes=duration_minutes)
        cursor = tz.localize(datetime.combine(current_date, window_start))
        window_end_dt = tz.localize(datetime.combine(current_date, window_end))

        while cursor + duration <= window_end_dt:
            slot_start = cursor
            slot_end = cursor + duration

            if slot_start >= earliest_bookable:
                occupied_start = (slot_start - timedelta(minutes=buffer_before)).astimezone(
                    pytz.UTC
                )
                occupied_end = (slot_end + timedelta(minutes=buffer_after)).astimezone(
                    pytz.UTC
                )

                # Time blocked for the whole team always wins, even where a person allows
                # several bookings in one slot
                overlaps = any(
                    occupied_start < block["end"] and block["start"] < occupied_end
                    for block in blocks
                )
                if not overlaps and not allow_multiple_per_slot:
                    for booking in day_bookings:
                        if occupied_start < booking["end"] and booking["start"] < occupied_end:
                            overlaps = True
                            break

                if not overlaps:
                    slots.append({"start": slot_start, "end": slot_end})

            cursor += duration

        return slots
