from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from customer.models import ContactAttachment


@receiver(post_delete, sender=ContactAttachment)
def remove_file(sender, instance, **kwargs):
    """Deleting a row doesn't delete its file. A signal covers every path, including the
    cascade when a guest or a whole account is deleted. Waits for the commit, so a
    rolled-back delete keeps its file."""
    storage, name = instance.file.storage, instance.file.name
    transaction.on_commit(lambda: storage.delete(name))
