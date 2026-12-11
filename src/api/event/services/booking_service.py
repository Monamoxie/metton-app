import logging
from typing import Any

from django.db import transaction

from event.enums import BookingStatus, EventTypes, RepeatOption
from event.exceptions import (
    BookingConflictError,
    BookingNotPendingError,
    ScheduleNotFoundError,
)
from event.models import Event, ScheduleBookingRules
from event.services.availability_service import AvailabilityService
from event.services.schedule_service import ScheduleService
from event.signals import booking_accepted, booking_created, booking_declined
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
    def create_booking(cls, host: User, validated_data: dict[str, Any]) -> Event:
        with transaction.atomic():
            cls._lock_host(host)
            return cls._create_booking(host, validated_data)

    @classmethod
    def _create_booking(cls, host: User, validated_data: dict[str, Any]) -> Event:
        frequency = cls.resolve_frequency(
            validated_data["repeat_type"], validated_data.get("days", [])
        )

        allow_multiple = False
        requires_approval = False
        buffer_before = 0
        buffer_after = 0
        try:
            schedule = ScheduleService.get_default_for_user(host)
            rules = getattr(schedule, "booking_rules", None)
            if rules:
                allow_multiple = rules.allow_multiple_per_slot
                requires_approval = rules.requires_approval
                buffer_before = rules.buffer_before_minutes
                buffer_after = rules.buffer_after_minutes
        except ScheduleNotFoundError:
            pass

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
            title=validated_data.get("title", ""),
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
        return cls.initial_status(cls._booking_rules(host).requires_approval)

    @staticmethod
    def _emit_on_commit(signal, booking: Event) -> None:
        """Send a booking lifecycle signal once the surrounding transaction commits. Uses
        send_robust so one failing receiver (an email, a future webhook) is logged and
        can't fail a booking that is already saved or stop the other receivers."""

        def send():
            for receiver, result in signal.send_robust(
                sender=BookingService, booking=booking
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

        rules = cls._booking_rules(booking.user)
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

        return booking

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

    @staticmethod
    def _require_pending(booking: Event) -> None:
        if booking.status != BookingStatus.PENDING.value:
            raise BookingNotPendingError()

    @staticmethod
    def _booking_rules(host: User) -> ScheduleBookingRules:
        """The host's booking rules, or an unsaved all-defaults set when they have none."""
        try:
            rules = getattr(ScheduleService.get_default_for_user(host), "booking_rules", None)
        except ScheduleNotFoundError:
            rules = None
        return rules or ScheduleBookingRules()
