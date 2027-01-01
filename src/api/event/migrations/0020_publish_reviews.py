from django.db import migrations, models


def publish(apps, schema_editor):
    """Reviews no longer wait for, or obey, the host."""
    apps.get_model("event", "Review").objects.exclude(status="published").update(status="published")


class Migration(migrations.Migration):
    dependencies = [("event", "0019_alter_bookingreminder_kind_review")]

    operations = [
        migrations.AlterField(
            model_name="review",
            name="status",
            field=models.CharField(
                choices=[("published", "Published"), ("hidden", "Hidden by Metton")],
                default="published",
                max_length=10,
            ),
        ),
        migrations.RunPython(publish, migrations.RunPython.noop),
    ]
