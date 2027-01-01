from pathlib import Path

from django.db import transaction

from customer.exceptions import AttachmentLimitReachedError, AttachmentNotAllowedError
from customer.models import Contact, ContactAttachment


class AttachmentService:
    MAX_BYTES = 10 * 1024 * 1024
    MAX_PER_CONTACT = 20
    # An allow list: anything a browser might run (html, svg, js) is left out
    EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".txt", ".csv", ".doc", ".docx", ".xls", ".xlsx"}

    @classmethod
    @transaction.atomic
    def add(cls, contact: Contact, upload) -> ContactAttachment:
        name = Path(upload.name).name
        if Path(name).suffix.lower() not in cls.EXTENSIONS or upload.size > cls.MAX_BYTES:
            raise AttachmentNotAllowedError()
        # The lock makes two uploads at once count each other
        Contact.objects.select_for_update().get(pk=contact.pk)
        if ContactAttachment.objects.filter(contact=contact).count() >= cls.MAX_PER_CONTACT:
            raise AttachmentLimitReachedError()
        return ContactAttachment.objects.create(
            contact=contact, file=upload, name=name[-150:], size=upload.size
        )
