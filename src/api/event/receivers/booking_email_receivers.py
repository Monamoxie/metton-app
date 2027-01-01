from django.dispatch import receiver

from event.enums import BookingStatus
from event.signals import (
    booking_accepted,
    booking_cancelled,
    booking_created,
    booking_declined,
    booking_rescheduled,
)
from event.utils import (
    send_booking_cancelled_emails,
    send_booking_confirmation_emails,
    send_booking_declined_email,
    send_booking_request_emails,
    send_booking_rescheduled_emails,
)


@receiver(booking_created)
def email_new_booking(sender, booking, **kwargs):
    """A request for the host to decide on, or a confirmation with the calendar invite."""
    if booking.status == BookingStatus.PENDING.value:
        send_booking_request_emails(booking)
    else:
        send_booking_confirmation_emails(booking)


@receiver(booking_accepted)
def email_accepted_booking(sender, booking, **kwargs):
    send_booking_confirmation_emails(booking)


@receiver(booking_declined)
def email_declined_booking(sender, booking, time_taken=False, **kwargs):
    send_booking_declined_email(booking, time_taken)


@receiver(booking_cancelled)
def email_cancelled_booking(sender, booking, cancelled_by="", previous_status="", **kwargs):
    send_booking_cancelled_emails(booking, cancelled_by, previous_status)


@receiver(booking_rescheduled)
def email_rescheduled_booking(sender, booking, **kwargs):
    send_booking_rescheduled_emails(booking)
