from customer.models import Contact


class TimelineService:
    """Everything that happened with a guest, newest first: their bookings, and the
    notes and files the host added."""

    MAX_ITEMS = 200

    @classmethod
    def for_contact(cls, contact: Contact) -> list[dict]:
        bookings = contact.bookings.select_related("calendar").order_by("-start_at")
        items = [
            {
                "type": "booking",
                "id": booking.id,
                "at": booking.start_at,
                "title": booking.title,
                "status": booking.status,
                "calendar": booking.calendar.name,
                "note": booking.note,
                "is_recurring": bool(booking.frequency),
                "no_show": booking.no_show,
            }
            for booking in bookings[: cls.MAX_ITEMS]
        ]
        items += [
            {"type": "note", "id": note.id, "at": note.created_at, "body": note.body}
            for note in contact.notes.order_by("-created_at")[: cls.MAX_ITEMS]
        ]
        items += [
            {"type": "file", "id": file.id, "at": file.created_at, "name": file.name, "size": file.size}
            for file in contact.attachments.order_by("-created_at")
        ]
        items.sort(key=lambda item: item["at"], reverse=True)
        return items[: cls.MAX_ITEMS]
