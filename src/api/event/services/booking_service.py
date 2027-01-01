import logging
from datetime import datetime
from typing import Any, Optional
from zoneinfo import ZoneInfo

from django.db import transaction
from django.utils import timezone

from event.enums import BookingStatus, EventTypes, RepeatOption
from event.exceptions import (
    BookingConflictError,
    BookingInPastError,
    BookingLengthError,
    BookingNotActiveError,
    BookingNotPendingError,
    BookingNotReschedulableError,
    BookingOutsideHoursError,
    NoShowNotAllowedError,
    ScheduleNotFoundError,
)
from event.models import Calendar, Event, EventType, Schedule
from event.services.availability_service import AvailabilityService
from event.services.booking_invite_service import BookingInviteService
from event.services.booking_occurrence_service import BookingOccurrenceService
from event.services.schedule_service import BookingSettings, ScheduleService
from event.signals import (
    booking_accepted,
    booking_cancelled,
    booking_created,
    booking_declined,
    booking_rescheduled,
)
from identity.models.user import User

logger = logging.getLogger(__name__)

ALL_DAYS = [str(day) for day in range(7)]


class BookingService:
    """Validates and creates a guest's PUBLIC booking against a host's schedule."""

    @staticmethod
    def resolve_frequency(repeat_type: str, days: list[str]) -> str:
        if repeat_type == RepeatOption.DAILY.value:
            return ",".join(ALL_DAYS)
        if repeat_type == RepeatOption.WEEKLY.value:
            return ",".join(days)
        return ""

    @staticmethod
    def _lock_host(host: User) -> None:
        """Hold a row lock on the host until the surrounding transaction ends. Bookings for
        one host then run one at a time, so the clash check and the insert can't interleave
        with another guest's (two requests could otherwise both pass the check and both be
        saved). Must be called inside transaction.atomic()."""
        User.objects.select_for_update().get(pk=host.pk)

    @classmethod
    def create_booking(
        cls,
        host: User,
        validated_data: dict[str, Any],
        calendar: Calendar = None,
        event_type: EventType = None,
    ) -> Event:
        """`calendar` is the host's own personal calendar a guest booked through its link.
        It is judged by that calendar's hours and buffers and the booking lands on it; a
        calendar with no hours set can't be booked. Without one, the host's default
        schedule and default calendar apply, as before."""
        if event_type is not None:
            validated_data = cls._as_event_type(validated_data, event_type)
        with transaction.atomic():
            cls._lock_host(host)
            return cls._create_booking(host, validated_data, calendar, event_type)

    @staticmethod
    def _as_event_type(validated_data: dict, event_type: EventType) -> dict:
        """Check the length matches the type, and name the booking after it so the type
        shows in emails, invites and the host's calendar."""
        length = datetime.combine(
            validated_data["end_date"], validated_data["end_time"]
        ) - datetime.combine(validated_data["start_date"], validated_data["start_time"])
        if length.total_seconds() != event_type.duration_minutes * 60:
            raise BookingLengthError()

        title = ": ".join(filter(None, [event_type.name, validated_data.get("title")]))
        return {**validated_data, "title": title[:100]}

    @classmethod
    def _create_booking(
        cls,
        host: User,
        validated_data: dict[str, Any],
        calendar: Calendar = None,
        event_type: EventType = None,
    ) -> Event:
        frequency = cls.resolve_frequency(
            validated_data["repeat_type"], validated_data.get("days", [])
        )

        if calendar is not None:
            try:
                schedule = ScheduleService.get_for_calendar(calendar)
            except ScheduleNotFoundError:
                raise BookingOutsideHoursError()
        else:
            calendar = Calendar.objects.default_for(host)
            try:
                schedule = ScheduleService.get_default_for_user(host)
            except ScheduleNotFoundError:
                schedule = None
        cls._require_working_hours(schedule, validated_data, frequency)
        settings = ScheduleService.booking_settings(schedule, calendar)
        allow_multiple = settings.allow_multiple_per_slot
        requires_approval = settings.requires_approval
        buffer_before = settings.buffer_before_minutes
        buffer_after = settings.buffer_after_minutes

        if AvailabilityService.overlaps_team_block(
            host,
            validated_data["start_date"],
            validated_data["start_time"],
            validated_data["end_date"],
            validated_data["end_time"],
            validated_data["user_timezone"],
            buffer_before,
            buffer_after,
            frequency,
            validated_data.get("end_recur"),
        ):
            raise BookingConflictError()

        if not allow_multiple and AvailabilityService.has_conflicting_booking(
            host,
            validated_data["start_date"],
            validated_data["start_time"],
            validated_data["end_date"],
            validated_data["end_time"],
            validated_data["user_timezone"],
            buffer_before,
            buffer_after,
            frequency,
            validated_data.get("end_recur"),
        ):
            raise BookingConflictError()

        booking = Event.objects.create(
            user=host,
            calendar=calendar,
            title=validated_data.get("title", ""),
            event_type=event_type,
            start_date=validated_data["start_date"],
            start_time=validated_data["start_time"],
            end_date=validated_data["end_date"],
            end_time=validated_data["end_time"],
            frequency=frequency,
            type=EventTypes.PUBLIC.value,
            note=validated_data.get("note", ""),
            timezone=validated_data["user_timezone"],
            attendees=validated_data["email"],
            end_recur=validated_data.get("end_recur"),
            status=cls.initial_status(requires_approval),
        )
        cls.notify_new_booking(booking)

        return booking

    @staticmethod
    def initial_status(requires_approval: bool) -> str:
        return (
            BookingStatus.PENDING.value
            if requires_approval
            else BookingStatus.CONFIRMED.value
        )

    @classmethod
    def status_for_host(cls, host: User) -> str:
        """The status a new booking with this host starts in."""
        try:
            schedule = ScheduleService.get_default_for_user(host)
        except ScheduleNotFoundError:
            schedule = None
        return cls.initial_status(ScheduleService.booking_settings(schedule).requires_approval)

    @staticmethod
    def _emit_on_commit(signal, booking: Event, **extra) -> None:
        """Send a booking lifecycle signal once the surrounding transaction commits. Uses
        send_robust so one failing receiver (an email, a future webhook) is logged and
        can't fail a booking that is already saved or stop the other receivers."""

        def send():
            for receiver, result in signal.send_robust(
                sender=BookingService, booking=booking, **extra
            ):
                if isinstance(result, Exception):
                    logger.error(
                        "Booking signal receiver %s failed for booking %s",
                        getattr(receiver, "__name__", receiver),
                        booking.pk,
                        exc_info=result,
                    )

        transaction.on_commit(send)

    @classmethod
    def notify_new_booking(cls, booking: Event) -> None:
        """Announce a just-saved booking (receivers email the guest and host)."""
        cls._emit_on_commit(booking_created, booking)

    @classmethod
    def accept_booking(cls, booking: Event) -> Event:
        """Confirm a pending booking. The slot may have been taken since it was requested
        (pending bookings don't block), so the conflict check runs again."""
        with transaction.atomic():
            cls._lock_host(booking.user)
            # Another request may have decided it, or confirmed a clashing one, while we waited
            booking.refresh_from_db()
            return cls._accept_booking(booking)

    @classmethod
    def _accept_booking(cls, booking: Event) -> Event:
        cls._require_pending(booking)

        rules = cls._booking_settings(booking)
        if not rules.allow_multiple_per_slot and AvailabilityService.has_conflicting_booking(
            booking.user,
            booking.start_date,
            booking.start_time,
            booking.end_date,
            booking.end_time,
            booking.timezone,
            rules.buffer_before_minutes,
            rules.buffer_after_minutes,
            booking.frequency,
            booking.end_recur,
        ):
            raise BookingConflictError()

        booking.status = BookingStatus.CONFIRMED.value
        booking.save(update_fields=["status"])
        cls._emit_on_commit(booking_accepted, booking)
        cls._decline_clashing_requests(booking)

        return booking

    @classmethod
    def _decline_clashing_requests(cls, accepted: Event) -> None:
        """Decline the host's other requests that can no longer be accepted now that this one
        holds the time, so those guests aren't left waiting. A request whose own rules allow
        several bookings in a slot stays pending. Must be called under the host's lock."""
        pending = Event.objects.filter(
            user=accepted.user,
            type=EventTypes.PUBLIC.value,
            status=BookingStatus.PENDING.value,
        ).exclude(pk=accepted.pk)

        for request in pending:
            rules = cls._booking_settings(request)
            if rules.allow_multiple_per_slot or not AvailabilityService.bookings_clash(
                request,
                accepted,
                rules.buffer_before_minutes,
                rules.buffer_after_minutes,
            ):
                continue
            request.status = BookingStatus.DECLINED.value
            request.save(update_fields=["status"])
            # Someone who asked twice is getting the confirmation; don't also turn them down
            same_guest = request.attendees.lower() == accepted.attendees.lower()
            if not same_guest:
                cls._emit_on_commit(booking_declined, request, time_taken=True)

    @classmethod
    def decline_booking(cls, booking: Event) -> Event:
        with transaction.atomic():
            cls._lock_host(booking.user)
            booking.refresh_from_db()
            cls._require_pending(booking)

            booking.status = BookingStatus.DECLINED.value
            booking.save(update_fields=["status"])
            cls._emit_on_commit(booking_declined, booking)

        return booking

    @classmethod
    def cancel_booking(cls, booking: Event, cancelled_by: str) -> Event:
        """Call off a pending or confirmed booking. cancelled_by is "host" or "guest" and
        only changes who the emails are written to. A repeating booking is cancelled whole."""
        with transaction.atomic():
            cls._lock_host(booking.user)
            booking.refresh_from_db()
            cls._require_active(booking)
            cls._require_upcoming(booking)

            previous_status = booking.status
            booking.status = BookingStatus.CANCELLED.value
            booking.revision += 1
            booking.save(update_fields=["status", "revision"])
            cls._emit_on_commit(
                booking_cancelled,
                booking,
                cancelled_by=cancelled_by,
                previous_status=previous_status,
            )

        return booking

    @classmethod
    def set_no_show(cls, booking: Event, no_show: bool) -> Event:
        """Record that the guest did not turn up, or take that back. A repeating booking
        has one record for all its dates, so it can't say which one was missed."""
        with transaction.atomic():
            cls._lock_host(booking.user)
            booking.refresh_from_db()
            if (
                booking.status != BookingStatus.CONFIRMED.value
                or booking.frequency
                or booking.end_at > timezone.now()
            ):
                raise NoShowNotAllowedError()
            booking.no_show = no_show
            booking.save(update_fields=["no_show"])

        return booking

    @classmethod
    def reschedule_booking(cls, booking: Event, validated_data: dict[str, Any]) -> Event:
        """Move a one-off booking to a new time. The clash check runs again, ignoring the
        booking's own old slot, and if the host approves bookings by hand it goes back to
        pending for them to approve the new time."""
        with transaction.atomic():
            cls._lock_host(booking.user)
            booking.refresh_from_db()
            cls._require_active(booking)
            cls._require_upcoming(booking)
            if BookingInviteService.recurring_days(booking):
                raise BookingNotReschedulableError()

            new_start = datetime.combine(
                validated_data["start_date"],
                validated_data["start_time"],
                tzinfo=ZoneInfo(validated_data["user_timezone"]),
            )
            if new_start <= timezone.now():
                raise BookingInPastError()

            cls._require_working_hours(cls._schedule_of(booking), validated_data)
            rules = cls._booking_settings(booking)
            if AvailabilityService.overlaps_team_block(
                booking.user,
                validated_data["start_date"],
                validated_data["start_time"],
                validated_data["end_date"],
                validated_data["end_time"],
                validated_data["user_timezone"],
                rules.buffer_before_minutes,
                rules.buffer_after_minutes,
            ):
                raise BookingConflictError()
            if not rules.allow_multiple_per_slot and AvailabilityService.has_conflicting_booking(
                booking.user,
                validated_data["start_date"],
                validated_data["start_time"],
                validated_data["end_date"],
                validated_data["end_time"],
                validated_data["user_timezone"],
                rules.buffer_before_minutes,
                rules.buffer_after_minutes,
                exclude_booking_id=booking.pk,
            ):
                raise BookingConflictError()

            booking.start_date = validated_data["start_date"]
            booking.start_time = validated_data["start_time"]
            booking.end_date = validated_data["end_date"]
            booking.end_time = validated_data["end_time"]
            booking.timezone = validated_data["user_timezone"]
            booking.status = cls.initial_status(rules.requires_approval)
            booking.revision += 1
            booking.save()
            cls._emit_on_commit(booking_rescheduled, booking)

        return booking

    @staticmethod
    def _require_working_hours(
        schedule: Optional[Schedule], validated_data: dict, frequency: str = ""
    ) -> None:
        """Every occurrence must fall inside the schedule's working hours. The booking page
        only offers such slots, but the API is public, so it is enforced here too. A host
        with no schedule yet (None) has set no hours, so nothing is checked."""
        if schedule is None:
            return

        occurrences = BookingOccurrenceService.occurrences_in_utc(
            validated_data["start_date"],
            validated_data["start_time"],
            validated_data["end_date"],
            validated_data["end_time"],
            validated_data["user_timezone"],
            frequency,
            validated_data.get("end_recur"),
        )
        if not AvailabilityService.is_within_working_hours(schedule, occurrences):
            raise BookingOutsideHoursError()

    @staticmethod
    def _require_active(booking: Event) -> None:
        if booking.status not in (
            BookingStatus.PENDING.value,
            BookingStatus.CONFIRMED.value,
        ):
            raise BookingNotActiveError()

    @staticmethod
    def _require_upcoming(booking: Event) -> None:
        """A one-off booking can only be changed before it starts, a repeating one until its
        last day."""
        if BookingInviteService.recurring_days(booking):
            if booking.end_recur and booking.end_recur < timezone.now().date():
                raise BookingInPastError()
            return

        start, _ = BookingInviteService.first_occurrence_window(booking)
        if start <= timezone.now():
            raise BookingInPastError()

    @staticmethod
    def _require_pending(booking: Event) -> None:
        if booking.status != BookingStatus.PENDING.value:
            raise BookingNotPendingError()

    @staticmethod
    def _schedule_of(booking: Event) -> Optional[Schedule]:
        """The schedule judging an existing booking, or None when the host has none."""
        try:
            return ScheduleService.get_for_booking(booking)
        except ScheduleNotFoundError:
            return None

    @classmethod
    def _booking_settings(cls, booking: Event) -> BookingSettings:
        return ScheduleService.booking_settings(cls._schedule_of(booking), booking.calendar)
