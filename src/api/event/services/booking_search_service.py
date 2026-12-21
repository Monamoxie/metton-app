from typing import Iterable, List, Optional, Tuple

from django.db.models import Q

from event.models import Calendar, Event
from event.services.calendar_access_service import CalendarAccessService
from identity.models.user import User


class BookingSearchService:
    """Find bookings across every calendar the user can see, in one query.

    Visibility comes from CalendarAccessService.visible_to, the same rule the calendar
    endpoints use, so a search can never reach a booking on a calendar the user can't
    open: a restricted team calendar the user isn't on simply contributes nothing."""

    MIN_QUERY_LENGTH = 2
    MAX_QUERY_LENGTH = 100

    @staticmethod
    def search(
        user: User,
        query: str,
        calendars: Optional[Iterable[Calendar]] = None,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Event], int]:
        """Bookings whose title, note or guest emails contain `query` (case-insensitive),
        newest first. `calendars` narrows the search to those calendars (the caller has
        already checked the user can see them). Returns (page, total matches)."""
        scope = CalendarAccessService.visible_to(user)
        if calendars is not None:
            scope = scope.filter(pk__in=[calendar.pk for calendar in calendars])

        bookings = Event.objects.filter(calendar__in=scope).filter(
            Q(title__icontains=query)
            | Q(note__icontains=query)
            | Q(attendees__icontains=query)
        )
        if status:
            bookings = bookings.filter(status=status)

        total = bookings.count()
        page = list(
            bookings.select_related("calendar", "calendar__workspace", "user")
            .order_by("-start_at", "-id")[offset : offset + limit]
        )
        return page, total
