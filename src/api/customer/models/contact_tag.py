from django.db import models
from django.db.models.functions import Lower

from core import settings


class ContactTag(models.Model):
    """A host's own label for their guests, such as "VIP"."""

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contact_tags"
    )
    name = models.CharField(max_length=30)

    class Meta:
        db_table = "customer_contact_tags"
        constraints = [
            models.UniqueConstraint("owner", Lower("name"), name="contact_tag_unique_per_owner")
        ]

    def __str__(self):
        return self.name
