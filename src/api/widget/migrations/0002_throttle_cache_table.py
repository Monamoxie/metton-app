from django.core.management import call_command
from django.db import migrations


def create_cache_table(apps, schema_editor):
    """The rate-limit counters live in a database table (see CACHES["throttle"]); make it
    here so no one has to remember a separate setup command."""
    call_command("createcachetable", "widget_throttle_cache", database=schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [("widget", "0001_initial")]

    operations = [migrations.RunPython(create_cache_table, migrations.RunPython.noop)]
