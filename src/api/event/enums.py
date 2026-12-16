from typing import Union
from enum import Enum


class EventTypes(Enum):
    PUBLIC = "1"
    BUSINESS_HOURS = "2"
    UNAVAILABLE = "3"

    @classmethod
    def options(cls):
        return [(key.value, key.get_name()) for key in cls]

    def get_name(self):
        """
        Reconstruct the name property and return a more friendly looking name
        """
        return self.name.replace("_", " ").title()

    @classmethod
    def get_name_by_value(cls, value: str) -> Union[str, None]:
        """
        Return the friendly name for a given value.
        """
        try:
            member = cls._value2member_map_.get(value)
            return member.get_name()
        except:
            raise ValueError(f"No member with value {value}")


class BookingStatus(Enum):
    """Only CONFIRMED bookings block a slot; PENDING ones wait for the host's decision.
    DECLINED is the host saying no to a request; CANCELLED is a booking that was
    accepted (or pending) and later called off by either side."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    DECLINED = "declined"
    CANCELLED = "cancelled"

    @classmethod
    def options(cls):
        return [(status.value, status.name.title()) for status in cls]


class RecurrenceTypes(Enum):
    NO_REPEAT = "no"
    EVERY_SUNDAY = "0"
    EVERY_MONDAY = "1"
    EVERY_TUESDAY = "2"
    EVERY_WEDNESDAY = "3"
    EVERY_THURSDAY = "4"
    EVERY_FRIDAY = "5"
    EVERY_SATURDAY = "6"

    @classmethod
    def options(cls):
        return {option.value: option.name.replace("_", " ").title() for option in cls}


class RepeatOption(Enum):
    """
    UI-only "Repeats" dropdown options for the booking frequency field. Never persisted —
    "daily"/"weekly" are resolved client-side into RecurrenceTypes day indices before submit.
    """

    NO_REPEAT = "no"
    DAILY = "daily"
    WEEKLY = "weekly"

    @classmethod
    def options(cls):
        labels = {
            "no": "Does not repeat",
            "daily": "Daily",
            "weekly": "Weekly",
        }
        return {option.value: labels[option.value] for option in cls}


class CalendarKind(Enum):
    """PERSONAL calendars belong to one user; TEAM calendars belong to a workspace and are
    reached through the members' workspace roles."""

    PERSONAL = "personal"
    TEAM = "team"

    @classmethod
    def options(cls):
        return [(kind.value, kind.name.title()) for kind in cls]


class CalendarLanguage(Enum):
    """Languages a calendar's booking page and emails can use. Only English has
    translations so far; add a value here when a new one ships."""

    EN = "en"

    @classmethod
    def options(cls):
        return [(language.value, language.name) for language in cls]


class CalendarAccessLevel(Enum):
    """What a person listed on a team calendar may do there. EDIT includes VIEW."""

    VIEW = "view"
    EDIT = "edit"

    @classmethod
    def options(cls):
        return [(level.value, level.name.title()) for level in cls]
