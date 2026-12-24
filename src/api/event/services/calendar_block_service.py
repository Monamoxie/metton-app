from datetime import datetime
from typing import List

from django.utils import timezone

from event.enums import CalendarKind
from event.exceptions import CalendarBlockNotFoundError
from event.models import Calendar, CalendarBlock
from event.services.calendar_access_service import CalendarAccessService


class CalendarBlockService:
    """Time that an owner or admin blocks on a team calendar for everyone who can see it.
    Every other service asks `for_user` and treats the result like a booking that always
    blocks, whatever the person's own rules say."""

    MAX_BLOCK_DAYS = 31

    @staticmethod
    def list_upcoming(calendar: Calendar) -> List[CalendarBlock]:
        """Blocks that haven't ended yet, soonest first."""
        return list(calendar.blocks.filter(end_at__gt=timezone.now()))

    @classmethod
    def create(cls, calendar: Calendar, actor, title: str, start: datetime, end: datetime):
        """Returns the block and, for each person it affects, how many confirmed bookings
        already sit inside it. Those bookings stay; only the count is shared, never who the
        guest is, so private appointments stay private."""
        block = CalendarBlock.objects.create(
            calendar=calendar, title=title, start_at=start, end_at=end, created_by=actor
        )
        return block, cls.affected_people(block)

    @staticmethod
    def delete(calendar: Calendar, block_id) -> None:
        deleted, _ = CalendarBlock.objects.filter(calendar=calendar, pk=block_id).delete()
        if not deleted:
            raise CalendarBlockNotFoundError()

    @staticmethod
    def for_user(user, start: datetime, end: datetime) -> List[dict]:
        """Blocks overlapping [start, end] that apply to this person: those on every team
        calendar they can see."""
        calendars = CalendarAccessService.visible_to(user).filter(kind=CalendarKind.TEAM.value)
        blocks = CalendarBlock.objects.filter(
            calendar__in=calendars, start_at__lt=end, end_at__gt=start
        ).select_related("calendar")
        return [
            {
                "id": block.id,
                "title": block.title,
                "calendar": block.calendar.name,
                "start": block.start_at,
                "end": block.end_at,
            }
            for block in blocks
        ]

    @staticmethod
    def affected_people(block: CalendarBlock) -> List[dict]:
        from event.services.availability_service import AvailabilityService

        day = block.start_at.date()
        last = block.end_at.date()
        people = []
        for user in CalendarAccessService.viewers(block.calendar):
            bookings = [
                booking
                for booking in AvailabilityService._existing_bookings_in_utc(user, day, last)
                if booking["start"] < block.end_at and block.start_at < booking["end"]
            ]
            if bookings:
                people.append({"name": user.name, "bookings": len(bookings)})
        return people
