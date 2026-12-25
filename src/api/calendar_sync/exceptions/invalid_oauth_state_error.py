class InvalidOAuthStateError(Exception):
    """The state sent back from Google is forged, expired, or belongs to another user."""
