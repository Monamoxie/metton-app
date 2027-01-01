import re
from typing import Iterable, List, Optional, Tuple

from django.db import IntegrityError, transaction
from django.db.models import Count, F, Max, Q
from django.utils import timezone

from customer.exceptions import DuplicateContactError
from customer.models import Contact, ContactTag
from event.enums import BookingStatus, EventTypes
from event.models import Event
from identity.models.user import User

CONFIRMED = BookingStatus.CONFIRMED.value


class ContactService:
    SORTS = {
        "recent": (F("last_booking_at").desc(nulls_last=True), "-created_at", "id"),
        "name": ("name", "email", "id"),
        "bookings": ("-booking_count", "email", "id"),
    }
    DETAIL_FIELDS = ("name", "phone", "company")

    @staticmethod
    def guest_emails(booking: Event) -> List[str]:
        emails = (part.strip().lower() for part in booking.attendees.split(","))
        return list(dict.fromkeys(email for email in emails if "@" in email))

    @classmethod
    def record_booking(cls, booking: Event) -> None:
        """File a guest's booking under their contact, creating it the first time."""
        for email in cls.guest_emails(booking):
            if email == booking.user.email.lower():
                continue
            contact, _ = Contact.objects.get_or_create(owner=booking.user, email=email)
            contact.bookings.add(booking)

    @staticmethod
    def with_metrics(queryset):
        """Booking figures counted by the database, so a list needs one query, not one
        per contact."""
        now = timezone.now()
        confirmed = Q(bookings__status=CONFIRMED)
        return queryset.annotate(
            booking_count=Count("bookings", filter=confirmed, distinct=True),
            cancelled_count=Count(
                "bookings",
                filter=Q(bookings__status=BookingStatus.CANCELLED.value),
                distinct=True,
            ),
            upcoming_count=Count(
                "bookings", filter=confirmed & Q(bookings__start_at__gt=now), distinct=True
            ),
            no_show_count=Count(
                "bookings", filter=confirmed & Q(bookings__no_show=True), distinct=True
            ),
            # What a no-show rate is out of: one-off bookings that have taken place
            attended_or_missed_count=Count(
                "bookings",
                filter=confirmed & Q(bookings__frequency="", bookings__end_at__lte=now),
                distinct=True,
            ),
            last_booking_at=Max(
                "bookings__start_at", filter=confirmed & Q(bookings__start_at__lte=now)
            ),
        )

    @classmethod
    def search(
        cls,
        owner: User,
        query: str = "",
        tag: str = "",
        sort: str = "recent",
        limit: int = 20,
        offset: int = 0,
    ) -> Tuple[List[Contact], int]:
        contacts = Contact.objects.filter(owner=owner)
        if query:
            contacts = contacts.filter(
                Q(name__icontains=query)
                | Q(email__icontains=query)
                | Q(company__icontains=query)
            )
        if tag:
            contacts = contacts.filter(tags__name__iexact=tag)
        total = contacts.count()
        page = (
            cls.with_metrics(contacts)
            .prefetch_related("tags")
            .order_by(*cls.SORTS[sort])[offset : offset + limit]
        )
        return list(page), total

    @staticmethod
    def no_show_rate(owner: User) -> Optional[int]:
        """Across all the host's guests, the percentage of past one-off bookings nobody
        turned up to. None until there is a past booking to judge."""
        past = Event.objects.filter(
            user=owner,
            type=EventTypes.PUBLIC.value,
            status=CONFIRMED,
            frequency="",
            end_at__lte=timezone.now(),
        )
        figures = past.aggregate(total=Count("id"), missed=Count("id", filter=Q(no_show=True)))
        if not figures["total"]:
            return None
        return round(100 * figures["missed"] / figures["total"])

    @classmethod
    def get_for(cls, owner: User, contact_id) -> Optional[Contact]:
        return (
            cls.with_metrics(Contact.objects.filter(owner=owner, pk=contact_id))
            .prefetch_related("tags")
            .first()
        )

    @classmethod
    @transaction.atomic
    def create(cls, owner: User, data: dict) -> Contact:
        email = data["email"].lower()
        try:
            with transaction.atomic():
                contact = Contact.objects.create(
                    owner=owner,
                    email=email,
                    **{field: data.get(field, "") for field in cls.DETAIL_FIELDS},
                )
        except IntegrityError:
            raise DuplicateContactError()
        contact.bookings.add(*cls._past_bookings(owner, email))
        if "tags" in data:
            cls.set_tags(contact, data["tags"])
        return cls.get_for(owner, contact.pk)

    @classmethod
    @transaction.atomic
    def update(cls, contact: Contact, data: dict) -> Contact:
        for field in cls.DETAIL_FIELDS:
            if field in data:
                setattr(contact, field, data[field])
        contact.save()
        if "tags" in data:
            cls.set_tags(contact, data["tags"])
        return cls.get_for(contact.owner, contact.pk)

    @classmethod
    def delete(cls, contact: Contact) -> None:
        """Forget the guest. Their bookings stay on the calendar."""
        owner = contact.owner
        contact.delete()
        cls._drop_unused_tags(owner)

    @classmethod
    def set_tags(cls, contact: Contact, names: Iterable[str]) -> None:
        tags = []
        for name in names:
            name = name.strip()
            tag = ContactTag.objects.filter(owner=contact.owner, name__iexact=name).first()
            tags.append(tag or ContactTag.objects.create(owner=contact.owner, name=name))
        contact.tags.set(tags)
        cls._drop_unused_tags(contact.owner)

    @staticmethod
    def tag_names(owner: User) -> List[str]:
        return list(
            ContactTag.objects.filter(owner=owner).order_by("name").values_list("name", flat=True)
        )

    @staticmethod
    def _drop_unused_tags(owner: User) -> None:
        ContactTag.objects.filter(owner=owner, contacts__isnull=True).delete()

    @staticmethod
    def _past_bookings(owner: User, email: str):
        """Bookings made with this address before the contact existed."""
        whole_address = rf"(^|,)\s*{re.escape(email)}\s*(,|$)"
        return Event.objects.filter(
            user=owner, type=EventTypes.PUBLIC.value, attendees__iregex=whole_address
        )
