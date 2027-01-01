from django.db import migrations


def backfill(apps, schema_editor):
    """Create contacts for the guests of bookings made before this app existed."""
    Event = apps.get_model("event", "Event")
    Contact = apps.get_model("customer", "Contact")

    for booking in Event.objects.filter(type="1").select_related("user").iterator():
        for part in booking.attendees.split(","):
            email = part.strip().lower()
            if "@" not in email or email == booking.user.email.lower():
                continue
            contact, _ = Contact.objects.get_or_create(owner=booking.user, email=email)
            contact.bookings.add(booking)


class Migration(migrations.Migration):
    dependencies = [("customer", "0001_initial"), ("event", "0016_remove_bookingreminder_one_reminder_per_occurrence_and_more")]

    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
