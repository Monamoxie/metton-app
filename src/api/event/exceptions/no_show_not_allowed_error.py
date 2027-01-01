class NoShowNotAllowedError(Exception):
    """Only a confirmed, one-off booking that has ended can be marked as a no-show."""
