class InvalidBookingLinkError(Exception):
    """A guest's manage link is tampered with, expired or points at no booking."""
