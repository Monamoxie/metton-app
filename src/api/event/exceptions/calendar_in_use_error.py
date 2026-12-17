class CalendarInUseError(Exception):
    """The calendar still holds bookings, so it can't be deleted."""
