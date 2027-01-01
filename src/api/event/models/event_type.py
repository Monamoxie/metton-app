import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core import settings


class EventType(models.Model):
    """A kind of meeting a host offers, e.g. "30-minute intro", with its own booking link."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="event_types"
    )
    name = models.CharField(max_length=60)
    duration_minutes = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(5), MaxValueValidator(480)]
    )
    description = models.CharField(max_length=500, blank=True)
    # false = not offered: gone from the booking page and its link
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_type"
        ordering = ["created_at", "id"]
