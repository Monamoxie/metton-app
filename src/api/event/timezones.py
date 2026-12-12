from datetime import date, datetime, time

import pytz


def local_to_utc(day: date, at: time, timezone_name: str) -> datetime:
    """A wall-clock date and time in an IANA timezone as an aware UTC datetime.
    localize() (not replace(tzinfo=)) so the offset is the one in force on that date,
    daylight saving included. A blank or unknown timezone is read as UTC."""
    try:
        tz = pytz.timezone(timezone_name) if timezone_name else pytz.UTC
    except pytz.UnknownTimeZoneError:
        tz = pytz.UTC
    return tz.localize(datetime.combine(day, at)).astimezone(pytz.UTC)
