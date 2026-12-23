from dataclasses import dataclass
from datetime import time
from typing import Optional, Union

from identity.models.user import User
from event.exceptions import (
    InvalidWeeklyHoursError,
    OverrideAlreadyExistsError,
    OverrideNotFoundError,
    ScheduleNotFoundError,
)
from event.models import (
    Schedule,
    ScheduleBookingRules,
    ScheduleOverride,
    ScheduleWeeklyHours,
)


@dataclass(frozen=True)
class BookingSettings:
    """The rules a booking is checked against: the schedule's booking rules, with the
    calendar's own buffers applied on top (the larger of the two wins)."""

    allow_multiple_per_slot: bool = False
    requires_approval: bool = False
    buffer_before_minutes: int = 0
    buffer_after_minutes: int = 0


class ScheduleService:
    @staticmethod
    def get_for_calendar(calendar) -> Schedule:
        """The working hours of one calendar. Raises ScheduleNotFoundError if it has none."""
        schedule = Schedule.objects.filter(calendar=calendar).order_by("-is_default", "id").first()
        if schedule is None:
            raise ScheduleNotFoundError()
        return schedule

    @staticmethod
    def get_or_create_for_calendar(calendar) -> Schedule:
        """The calendar's working hours, started empty (in the calendar's timezone) if it has
        none yet. Personal calendars only: the schedule belongs to the calendar's owner."""
        schedule = Schedule.objects.filter(calendar=calendar).order_by("-is_default", "id").first()
        if schedule is None:
            schedule = Schedule.objects.create(
                user=calendar.owner,
                calendar=calendar,
                name="Working Hours",
                timezone=calendar.timezone,
                is_default=not Schedule.objects.filter(user=calendar.owner, is_default=True).exists(),
            )
        return schedule

    @staticmethod
    def get_for_booking(booking) -> Schedule:
        """The schedule a booking is judged by: its calendar's, or, for a calendar with no
        hours of its own, the host's default."""
        try:
            return ScheduleService.get_for_calendar(booking.calendar)
        except ScheduleNotFoundError:
            return ScheduleService.get_default_for_user(booking.user)

    @staticmethod
    def booking_settings(schedule: Optional[Schedule], calendar=None) -> BookingSettings:
        """Booking rules from the schedule (all defaults without one), with the calendar's
        buffers applied. `calendar` defaults to the schedule's own."""
        rules = getattr(schedule, "booking_rules", None) if schedule else None
        calendar = calendar or (schedule.calendar if schedule else None)
        before = getattr(calendar, "buffer_before_minutes", 0)
        after = getattr(calendar, "buffer_after_minutes", 0)
        return BookingSettings(
            allow_multiple_per_slot=bool(rules and rules.allow_multiple_per_slot),
            requires_approval=bool(rules and rules.requires_approval),
            buffer_before_minutes=max(before, rules.buffer_before_minutes if rules else 0),
            buffer_after_minutes=max(after, rules.buffer_after_minutes if rules else 0),
        )

    @staticmethod
    def get_default_for_user(user: User) -> Schedule:
        schedule = Schedule.objects.filter(user=user, is_default=True).first()
        if not schedule:
            raise ScheduleNotFoundError()
        return schedule

    @staticmethod
    def get_or_create_default_for_user(user: User) -> Schedule:
        schedule, _ = Schedule.objects.get_or_create(
            user=user,
            is_default=True,
            defaults={"name": "Working Hours", "timezone": "UTC"},
        )
        return schedule

    @staticmethod
    def replace_weekly_hours(
        schedule: Schedule, weekly_hours: list[dict]
    ) -> list[ScheduleWeeklyHours]:
        for entry in weekly_hours:
            start: time = entry["start_time"]
            end: time = entry["end_time"]
            if end <= start:
                raise InvalidWeeklyHoursError()

        ScheduleWeeklyHours.objects.filter(schedule=schedule).delete()
        created = ScheduleWeeklyHours.objects.bulk_create(
            [
                ScheduleWeeklyHours(
                    schedule=schedule,
                    day_of_week=entry["day_of_week"],
                    start_time=entry["start_time"],
                    end_time=entry["end_time"],
                )
                for entry in weekly_hours
            ]
        )
        return created

    @staticmethod
    def add_override(
        schedule: Schedule,
        date,
        is_unavailable: bool,
        start_time: Union[time, None] = None,
        end_time: Union[time, None] = None,
    ) -> ScheduleOverride:
        if ScheduleOverride.objects.filter(schedule=schedule, date=date).exists():
            raise OverrideAlreadyExistsError()

        return ScheduleOverride.objects.create(
            schedule=schedule,
            date=date,
            is_unavailable=is_unavailable,
            start_time=start_time,
            end_time=end_time,
        )

    @staticmethod
    def remove_override(schedule: Schedule, date) -> None:
        deleted, _ = ScheduleOverride.objects.filter(
            schedule=schedule, date=date
        ).delete()
        if not deleted:
            raise OverrideNotFoundError()

    @staticmethod
    def update_booking_rules(schedule: Schedule, **fields) -> ScheduleBookingRules:
        rules, _ = ScheduleBookingRules.objects.get_or_create(schedule=schedule)
        for field, value in fields.items():
            setattr(rules, field, value)
        rules.save()
        return rules
