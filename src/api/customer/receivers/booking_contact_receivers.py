from django.dispatch import receiver

from customer.services import ContactService
from event.signals import booking_created


@receiver(booking_created)
def record_guest(sender, booking, **kwargs):
    ContactService.record_booking(booking)
