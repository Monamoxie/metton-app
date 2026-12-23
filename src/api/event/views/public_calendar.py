from typing import Optional
from uuid import UUID

from event.enums import CalendarKind
from event.models import Calendar


def find_bookable_calendar(host, raw) -> Optional[Calendar]:
    """The host's own personal calendar a public booking link points at, or None.
    Malformed, unknown and someone else's ids all look the same to the caller, so links
    can't be used to find out which calendars exist."""
    try:
        public_id = UUID(str(raw))
    except ValueError:
        return None
    return Calendar.objects.filter(
        public_id=public_id, owner=host, kind=CalendarKind.PERSONAL.value
    ).first()
