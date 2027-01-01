import uuid

from django.db import models

from core import settings


class Contact(models.Model):
    """A guest as one host knows them. The same person booking two hosts is two contacts,
    so one host never sees what another wrote about them."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contacts"
    )
    # Always stored lower-case, so one person is one contact however they typed it
    email = models.EmailField()
    name = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    company = models.CharField(max_length=100, blank=True)
    # A link table rather than matching on Event.attendees (comma-separated text) at read
    # time, so the database can count and sort bookings per contact
    bookings = models.ManyToManyField("event.Event", blank=True, related_name="contacts")
    tags = models.ManyToManyField("customer.ContactTag", blank=True, related_name="contacts")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "customer_contacts"
        constraints = [
            models.UniqueConstraint(fields=["owner", "email"], name="contact_unique_email_per_owner")
        ]

    def __str__(self):
        return self.name or self.email
