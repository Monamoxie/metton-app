from django.db import migrations


def put_existing_rows_on_default_calendars(apps, schema_editor):
    """Every user who already has bookings or schedules gets a default personal calendar,
    and those rows are moved onto it. The calendar takes its timezone from the user's
    default schedule, so nothing changes about how their hours are read."""
    Calendar = apps.get_model("event", "Calendar")
    Event = apps.get_model("event", "Event")
    Schedule = apps.get_model("event", "Schedule")

    user_ids = set(Event.objects.values_list("user_id", flat=True)) | set(
        Schedule.objects.values_list("user_id", flat=True)
    )
    for user_id in user_ids:
        schedule = (
            Schedule.objects.filter(user_id=user_id).order_by("-is_default", "id").first()
        )
        calendar = Calendar.objects.filter(owner_id=user_id, is_default=True).first()
        if calendar is None:
            calendar = Calendar.objects.create(
                owner_id=user_id,
                kind="personal",
                name="My calendar",
                is_default=True,
                timezone=schedule.timezone if schedule else "UTC",
            )
        Event.objects.filter(user_id=user_id, calendar__isnull=True).update(calendar=calendar)
        Schedule.objects.filter(user_id=user_id, calendar__isnull=True).update(calendar=calendar)


class Migration(migrations.Migration):

    dependencies = [
        ("event", "0010_bookings_and_schedules_on_calendars"),
    ]

    operations = [
        # Moving rows back isn't needed: the columns are dropped when 0010 is reversed
        migrations.RunPython(put_existing_rows_on_default_calendars, migrations.RunPython.noop),
    ]
