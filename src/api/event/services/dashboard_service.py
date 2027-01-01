from datetime import datetime, timezone as dt_timezone

from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from event.enums import BookingStatus, EventTypes
from event.models import Event
from identity.models.user import User

MONTHS_SHOWN = 6


class DashboardService:
    """The host's own booking numbers. A repeating booking counts once."""

    @classmethod
    def stats(cls, host: User, now: datetime = None) -> dict:
        now = now or timezone.now()
        bookings = Event.objects.filter(user=host, type=EventTypes.PUBLIC.value)
        confirmed = bookings.filter(status=BookingStatus.CONFIRMED.value)
        still_ahead = Q(frequency="", start_at__gt=now) | (
            ~Q(frequency="") & Q(end_recur__gte=now.date())
        )

        return {
            "total": confirmed.count(),
            "upcoming": bookings.filter(
                still_ahead,
                status__in=[BookingStatus.CONFIRMED.value, BookingStatus.PENDING.value],
            ).count(),
            "pending": bookings.filter(
                still_ahead, status=BookingStatus.PENDING.value
            ).count(),
            "months": cls._by_month(confirmed, now),
        }

    @staticmethod
    def _by_month(bookings, now: datetime) -> list[dict]:
        """The last MONTHS_SHOWN months up to this one (UTC), empty ones included."""
        index = now.year * 12 + now.month - 1
        months = [
            datetime(value // 12, value % 12 + 1, 1, tzinfo=dt_timezone.utc)
            for value in range(index - MONTHS_SHOWN + 1, index + 2)
        ]
        counts = {
            row["month"]: row["bookings"]
            for row in bookings.filter(start_at__gte=months[0], start_at__lt=months[-1])
            .annotate(month=TruncMonth("start_at", tzinfo=dt_timezone.utc))
            .values("month")
            .annotate(bookings=Count("id"))
        }

        return [
            {"month": month.strftime("%Y-%m"), "bookings": counts.get(month, 0)}
            for month in months[:-1]
        ]
