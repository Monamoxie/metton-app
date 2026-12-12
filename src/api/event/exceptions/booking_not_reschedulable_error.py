class BookingNotReschedulableError(Exception):
    """Repeating bookings can be cancelled but not moved."""
