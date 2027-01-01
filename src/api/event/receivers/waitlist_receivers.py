from django.dispatch import receiver

from event.enums import BookingStatus
from event.services.waitlist_service import WaitlistService
from event.signals import booking_cancelled, booking_created


@receiver(booking_cancelled)
def offer_freed_time(sender, booking, previous_status="", **kwargs):
    # A pending booking never blocked its time, so calling one off frees nothing
    if previous_status == BookingStatus.CONFIRMED.value:
        WaitlistService.notify_freed(booking)


@receiver(booking_created)
def drop_from_waitlist(sender, booking, **kwargs):
    WaitlistService.remove_booked(booking)
