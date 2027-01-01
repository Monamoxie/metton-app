import re
from datetime import timedelta

from django.conf import settings
from django.core import signing
from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.utils import timezone

from event.enums import BookingStatus, EventTypes
from event.exceptions import InvalidBookingLinkError, ReviewNotAllowedError
from event.models import BookingReminder, Event, Review
from event.services.booking_invite_service import BookingInviteService
from event.services.booking_occurrence_service import BookingOccurrenceService
from identity.models.user import User


class ReviewService:
    SALT = "metton.booking.review"
    LINK_MAX_AGE_SECONDS = 90 * 24 * 60 * 60
    # How long after a meeting the request goes out, and how old a meeting may be for one
    DELAY = timedelta(hours=1)
    MAX_AGE = timedelta(hours=24)
    # A guest who never answers is asked this many times by a host, ever, and not again
    # until the gap has passed
    MAX_REQUESTS_PER_GUEST = 2
    ASK_AGAIN_AFTER = timedelta(days=30)
    PUBLIC_LIMIT = 20

    @classmethod
    def review_url(cls, booking: Event) -> str:
        base = (settings.FRONTEND_BASE_URL or "").rstrip("/")
        return f"{base}/review/{signing.dumps(str(booking.id), salt=cls.SALT)}"

    @classmethod
    def booking_for_token(cls, token: str) -> Event:
        try:
            booking_id = signing.loads(token, salt=cls.SALT, max_age=cls.LINK_MAX_AGE_SECONDS)
        except signing.BadSignature:
            raise InvalidBookingLinkError()
        booking = Event.objects.select_related("user").filter(id=booking_id).first()
        if booking is None:
            raise InvalidBookingLinkError()
        return booking

    @staticmethod
    def _is_the_host(host: User, email: str) -> bool:
        return email.strip().lower() == host.email.lower()

    @classmethod
    def can_review(cls, booking: Event) -> bool:
        # A no-show mark doesn't count here: the host sets it, so it would let them
        # silence a guest
        # A host who books themselves can't then rate themselves
        if any(
            cls._is_the_host(booking.user, email)
            for email in BookingInviteService.guest_emails(booking)
        ):
            return False
        return (
            booking.status == BookingStatus.CONFIRMED.value
            and booking.start_at <= timezone.now()
            and not Review.objects.filter(booking=booking).exists()
        )

    @classmethod
    def submit(cls, booking: Event, rating: int, text: str = "", author_name: str = "") -> Review:
        if not cls.can_review(booking):
            raise ReviewNotAllowedError()
        try:
            with transaction.atomic():
                return Review.objects.create(
                    host=booking.user,
                    booking=booking,
                    rating=rating,
                    text=text,
                    author_name=author_name,
                )
        except IntegrityError:  # the form was sent twice at once
            raise ReviewNotAllowedError()

    @classmethod
    def public_summary(cls, host: User) -> dict:
        published = Review.objects.filter(host=host, status=Review.Status.PUBLISHED)
        figures = published.aggregate(count=Count("id"), average=Avg("rating"))
        average = figures["average"]
        return {
            "count": figures["count"],
            "average": round(average, 1) if average is not None else None,
            "reviews": list(published[: cls.PUBLIC_LIMIT]),
        }

    @classmethod
    def _may_ask(cls, host: User, email: str, now) -> bool:
        """False once this guest has reviewed this host, has had every request they are
        going to get, or was asked recently."""
        # The whole address: "ann@x.com" must not count the requests sent to "joann@x.com"
        whole_address = rf"(^|,)\s*{re.escape(email)}\s*(,|$)"
        if Review.objects.filter(host=host, booking__attendees__iregex=whole_address).exists():
            return False
        asked = BookingReminder.objects.filter(
            kind=BookingReminder.Kind.REVIEW_REQUEST,
            event__user=host,
            event__attendees__iregex=whole_address,
        )
        if asked.filter(sent_at__gte=now - cls.ASK_AGAIN_AFTER).exists():
            return False
        return asked.count() < cls.MAX_REQUESTS_PER_GUEST

    @classmethod
    def due(cls, now=None) -> list:
        """[(event, start)] for meetings that ended lately and whose guest should be asked."""
        now = now or timezone.now()
        today = now.date()
        candidates = (
            Event.objects.filter(
                status=BookingStatus.CONFIRMED.value,
                type=EventTypes.PUBLIC.value,
                user__review_requests_enabled=True,
                start_at__lte=now,
                review__isnull=True,
            )
            .exclude(frequency="", end_at__lt=now - cls.MAX_AGE)
            .exclude(frequency__gt="", end_recur__lt=today - timedelta(days=2))
            .exclude(reminders__kind=BookingReminder.Kind.REVIEW_REQUEST)
            .select_related("user", "calendar")
        )

        due = []
        for event in candidates:
            for occurrence in BookingOccurrenceService.occurrences_in_utc(
                event.start_date,
                event.start_time,
                event.end_date,
                event.end_time,
                event.timezone,
                event.frequency,
                event.end_recur,
                range_start=today - timedelta(days=2),
                range_end=today + timedelta(days=1),
            ):
                end = occurrence["end"]
                if end + cls.DELAY <= now and end >= now - cls.MAX_AGE:
                    due.append((event, occurrence["start"]))
                    break
        return due

    @classmethod
    def send_due(cls, now=None) -> int:
        from event.utils import send_review_request_email

        now = now or timezone.now()
        sent = 0
        for event, start in cls.due(now):
            guests = [
                email
                for email in BookingInviteService.guest_emails(event)
                if not cls._is_the_host(event.user, email) and cls._may_ask(event.user, email, now)
            ]
            if not guests:
                continue
            try:
                with transaction.atomic():
                    record = BookingReminder.objects.create(
                        event=event,
                        occurrence_start=start,
                        kind=BookingReminder.Kind.REVIEW_REQUEST,
                    )
            except IntegrityError:
                continue  # another worker is on it

            if send_review_request_email(event, guests[0]):
                sent += 1
            else:
                record.delete()  # not queued, so let the next run try again
        return sent
