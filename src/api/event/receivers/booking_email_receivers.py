from django.dispatch import receiver

from event.enums import BookingStatus
from event.signals import booking_accepted, booking_created, booking_declined
from event.utils import (
    send_booking_confirmation_emails,
    send_booking_declined_email,
    send_booking_request_emails,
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
def email_declined_booking(sender, booking, **kwargs):
    send_booking_declined_email(booking)
