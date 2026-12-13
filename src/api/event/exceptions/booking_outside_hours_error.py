class BookingOutsideHoursError(Exception):
    """The requested time isn't inside the host's working hours."""
