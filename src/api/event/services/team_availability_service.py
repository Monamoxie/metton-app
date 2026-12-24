from datetime import date, datetime, time, timedelta, timezone
from typing import List, Tuple

from event.enums import BookingStatus
from event.models import Calendar
from event.services.calendar_block_service import CalendarBlockService
from event.services.calendar_access_service import CalendarAccessService
from event.services.calendar_service import CalendarService

Interval = Tuple  # (start, end) datetimes, start < end


class TeamAvailabilityService:
    """One view of a team calendar's people: when each is busy, when each works, and the
    windows when all of them are free at once.

    Busy time is every confirmed booking the person has, on any of their calendars, as
    bare times: viewers learn that someone is busy, never with whom or why. Working hours
    come from each person's own default schedule, so someone without one is never
    available. Like the dashboard calendar, ranges run a day either side of the dates
    asked for, and all times are UTC."""

    @classmethod
    def get(cls, calendar: Calendar, start_date: date, end_date: date) -> dict:
        members = []
        for user in CalendarAccessService.viewers(calendar):
            # Time an admin blocked for the team counts as busy for everyone
            blocks = CalendarBlockService.for_user(
                user,
                datetime.combine(start_date - timedelta(days=1), time.min, tzinfo=timezone.utc),
                datetime.combine(end_date + timedelta(days=2), time.min, tzinfo=timezone.utc),
            )
            busy = cls.merge(
                [
                    (booking["start"], booking["end"])
                    for booking in CalendarService.get_bookings(user, start_date, end_date)
                    if booking["status"] == BookingStatus.CONFIRMED.value
                ]
                + [(block["start"], block["end"]) for block in blocks]
            )
            working = cls.merge(
                (window["start"], window["end"])
                for window in CalendarService.get_working_hours(user, start_date, end_date)
            )
            members.append({"user": user, "busy": busy, "working_hours": working})

        return {"members": members, "all_free": cls.all_free(members)}

    @classmethod
    def all_free(cls, members: List[dict]) -> List[Interval]:
        """Where everyone is at work and nobody has a booking."""
        if not members:
            return []
        common = members[0]["working_hours"]
        for member in members[1:]:
            common = cls.intersect(common, member["working_hours"])
        everyone_busy = cls.merge(
            interval for member in members for interval in member["busy"]
        )
        return cls.subtract(common, everyone_busy)

    @staticmethod
    def merge(intervals) -> List[Interval]:
        """Sort, and join intervals that overlap or touch."""
        merged: List[list] = []
        for start, end in sorted(intervals):
            if end <= start:
                continue
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        return [(start, end) for start, end in merged]

    @staticmethod
    def intersect(first: List[Interval], second: List[Interval]) -> List[Interval]:
        """The time both merged lists cover."""
        result, i, j = [], 0, 0
        while i < len(first) and j < len(second):
            start = max(first[i][0], second[j][0])
            end = min(first[i][1], second[j][1])
            if start < end:
                result.append((start, end))
            if first[i][1] < second[j][1]:
                i += 1
            else:
                j += 1
        return result

    @staticmethod
    def subtract(free: List[Interval], busy: List[Interval]) -> List[Interval]:
        """`free` with the `busy` stretches cut out. Both must be merged lists."""
        result = []
        for start, end in free:
            cursor = start
            for busy_start, busy_end in busy:
                if busy_end <= cursor:
                    continue
                if busy_start >= end:
                    break
                if busy_start > cursor:
                    result.append((cursor, busy_start))
                cursor = max(cursor, busy_end)
            if cursor < end:
                result.append((cursor, end))
        return result
