import uuid

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from core import settings


class Review(models.Model):
    """What a guest said after a booking. Published as soon as it is sent: a host who could
    choose would only show the good ones. Only Metton staff can hide one (abuse, bots),
    in the Django admin."""

    class Status(models.TextChoices):
        PUBLISHED = "published", "Published"
        HIDDEN = "hidden", "Hidden by Metton"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews"
    )
    # One review per booking, which is also what makes the emailed link single-use
    booking = models.OneToOneField("event.Event", on_delete=models.CASCADE, related_name="review")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    text = models.TextField(blank=True, max_length=1000)
    author_name = models.CharField(blank=True, max_length=60)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PUBLISHED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "event_reviews"
        ordering = ["-created_at", "id"]
        indexes = [models.Index(fields=["host", "status"], name="review_host_status_idx")]
        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=1, rating__lte=5), name="review_rating_one_to_five"
            )
        ]
