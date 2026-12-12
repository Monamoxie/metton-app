from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("event", "0005_event_start_at_end_at"),
    ]

    operations = [
        migrations.AlterField(
            model_name="event",
            name="start_at",
            field=models.DateTimeField(editable=False),
        ),
        migrations.AlterField(
            model_name="event",
            name="end_at",
            field=models.DateTimeField(editable=False),
        ),
    ]
