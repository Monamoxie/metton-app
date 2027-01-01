class WaitlistNotNeededError(Exception):
    """The day is not full: it has free times, or the host takes no bookings on it."""
