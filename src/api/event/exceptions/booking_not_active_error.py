class BookingNotActiveError(Exception):
    """The booking is already cancelled or declined, so it can't be changed."""
