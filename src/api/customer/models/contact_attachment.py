import uuid
from pathlib import Path

from django.db import models

from customer.storage import PrivateStorage


def attachment_path(instance, filename: str) -> str:
    # A random name on disk: what the uploader called the file is only kept as text
    return f"guest_files/{instance.contact_id}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}"


class ContactAttachment(models.Model):
    """A file the host filed under a guest, such as an invoice or their feedback."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    contact = models.ForeignKey(
        "customer.Contact", on_delete=models.CASCADE, related_name="attachments"
    )
    file = models.FileField(upload_to=attachment_path, storage=PrivateStorage, max_length=255)
    name = models.CharField(max_length=150)
    size = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "customer_contact_attachments"
