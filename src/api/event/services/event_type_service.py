from typing import Optional
from uuid import UUID

from django.db import transaction

from event.exceptions import EventTypeLimitReachedError
from event.models import EventType
from identity.models.user import User

MAX_EVENT_TYPES = 20


class EventTypeService:
    @staticmethod
    def list_for(user: User):
        return EventType.objects.filter(user=user)

    @classmethod
    def find_bookable(cls, host: User, raw) -> Optional[EventType]:
        """The host's active event type with this id, or None. Malformed, unknown, switched
        off and someone else's ids all look the same to the caller."""
        try:
            pk = UUID(str(raw))
        except ValueError:
            return None
        return cls.list_for(host).filter(pk=pk, is_active=True).first()

    @classmethod
    def create(cls, user: User, data: dict) -> EventType:
        with transaction.atomic():
            # Two quick requests must not both pass the count
            User.objects.select_for_update().get(pk=user.pk)
            if cls.list_for(user).count() >= MAX_EVENT_TYPES:
                raise EventTypeLimitReachedError()
            return EventType.objects.create(user=user, **data)
