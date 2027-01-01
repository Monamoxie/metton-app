import uuid

from django.db import models


class ContactNote(models.Model):
    """The host's private note about a guest. Never shown to the guest."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contact = models.ForeignKey(
        "customer.Contact", on_delete=models.CASCADE, related_name="notes"
    )
    body = models.TextField(max_length=2000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "customer_contact_notes"
