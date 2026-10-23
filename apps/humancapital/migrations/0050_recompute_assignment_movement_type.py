from importlib import import_module

from django.db import migrations

# 0047 first ran with an earlier rule that treated blank rows (no position) as an employee's first assignment.
# Recompute every movement type with the current rule; employment status is left as is.


def recompute(apps, schema_editor):
    apps.get_model("humancapital", "Assignment").objects.update(movement_type="")
    import_module("apps.humancapital.migrations.0047_backfill_assignment_track_record").backfill(apps, schema_editor)


class Migration(migrations.Migration):

    dependencies = [
        ("humancapital", "0049_assignment_track_record_db_default"),
    ]

    operations = [
        migrations.RunPython(recompute, migrations.RunPython.noop),
    ]
