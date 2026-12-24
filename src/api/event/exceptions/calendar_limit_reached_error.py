class CalendarLimitReachedError(Exception):
    """The person already has as many personal calendars as their plan allows."""

    def __init__(self, limit: int):
        super().__init__(limit)
        self.limit = limit
