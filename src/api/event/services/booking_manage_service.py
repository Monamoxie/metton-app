from django.conf import settings
from django.core import signing
from django.utils import timezone

from event.enums import BookingStatus, EventTypes
from event.exceptions import InvalidBookingLinkError
from event.models import Event
from event.services.booking_invite_service import BookingInviteService


class BookingManageService:
    """The link a guest gets in their emails to view, cancel or reschedule their booking
    without an account. The link carries the booking id inside a signed token: nothing is
    stored, it can't be forged or edited, and it stops working after MAX_AGE_SECONDS."""

    SALT = "metton.booking.manage"
    MAX_AGE_SECONDS = 400 * 24 * 60 * 60

    @classmethod
    def make_token(cls, booking: Event) -> str:
        return signing.dumps(str(booking.id), salt=cls.SALT, compress=False)

    @classmethod
    def manage_url(cls, booking: Event) -> str:
        base = (settings.FRONTEND_BASE_URL or "").rstrip("/")
        return f"{base}/manage/{cls.make_token(booking)}"

    @classmethod
    def booking_for_token(cls, token: str) -> Event:
        try:
            booking_id = signing.loads(token, salt=cls.SALT, max_age=cls.MAX_AGE_SECONDS)
        except signing.BadSignature:  # also covers an expired signature
            raise InvalidBookingLinkError()

        booking = (
            Event.objects.select_related("user")
            .filter(id=booking_id, type=EventTypes.PUBLIC.value)
            .first()
        )
        if booking is None:
            raise InvalidBookingLinkError()
        return booking

    @classmethod
    def describe(cls, booking: Event) -> dict:
        """What the guest's manage page shows, with times in UTC for the browser to localise."""
        start, end = BookingInviteService.first_occurrence_window(booking)
        is_recurring = bool(BookingInviteService.recurring_days(booking))
        active = booking.status in (
            BookingStatus.PENDING.value,
            BookingStatus.CONFIRMED.value,
        )
        # A one-off booking can be changed until it starts; a repeating one until its last day
        if is_recurring:
            upcoming = not booking.end_recur or booking.end_recur >= timezone.now().date()
        else:
            upcoming = start > timezone.now()

        return {
            "id": booking.id,
            "title": booking.title,
            "status": booking.status,
            "host_name": booking.user.name or booking.user.email,
            "host_public_id": booking.user.public_id,
            "start": start,
            "end": end,
            "timezone": booking.timezone,
            "note": booking.note,
            "is_recurring": is_recurring,
            "can_cancel": active and upcoming,
            "can_reschedule": active and upcoming and not is_recurring,
        }
