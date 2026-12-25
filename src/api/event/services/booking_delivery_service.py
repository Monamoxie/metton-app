from event.models import Event


class BookingDeliveryService:
    """Keeps track of guest addresses our emails could not reach."""

    @staticmethod
    def addresses(event: Event) -> list:
        return [a.strip() for a in event.undeliverable_emails.split(",") if a.strip()]

    @classmethod
    def record_undeliverable(cls, booking_id, addresses) -> list:
        """Remember addresses the mail server refused and tell the host about the new ones.
        Returns the addresses that were new. An address is only reported once, however many
        emails to it fail (confirmation, then a reminder, then a cancellation...)."""
        event = Event.objects.select_related("user").filter(pk=booking_id).first()
        if event is None:
            return []

        known = {a.lower() for a in cls.addresses(event)}
        new = []
        for address in addresses:
            if address.lower() not in known:
                known.add(address.lower())
                new.append(address)
        if not new:
            return []

        event.undeliverable_emails = ",".join([*cls.addresses(event), *new])
        event.save(update_fields=["undeliverable_emails"])

        # Imported here: event.utils imports the services package
        from event.utils import send_guest_unreachable_email

        send_guest_unreachable_email(event, new)
        return new
