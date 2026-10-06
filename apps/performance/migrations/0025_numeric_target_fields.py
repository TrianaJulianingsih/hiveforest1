from decimal import Decimal, InvalidOperation

from django.db import migrations, models


def convert_goal_targets(apps, schema_editor):
    PerformanceGoal = apps.get_model("performance", "PerformanceGoal")

    for goal in PerformanceGoal.objects.all().iterator():
        numeric = None
        raw = getattr(goal, "target", None)
        if raw not in (None, ""):
            try:
                numeric = Decimal(str(raw).strip().replace(",", ""))
            except (InvalidOperation, ValueError):
                numeric = None
        if numeric is None and goal.value is not None:
            numeric = goal.value
        if numeric is not None:
            goal.target = str(numeric)
            goal.save(update_fields=["target"])


def convert_entry_metrics(apps, schema_editor):
    Entry = apps.get_model("performance", "EmployeePerformanceGoalEntry")

    for entry in Entry.objects.all().iterator():
        updates = {}
        for field_name in ("target", "achievement"):
            raw = getattr(entry, field_name, None)
            if raw in (None, ""):
                updates[field_name] = None
                continue
            try:
                updates[field_name] = Decimal(str(raw).strip().replace(",", ""))
            except (InvalidOperation, ValueError):
                updates[field_name] = None
        for key, val in updates.items():
            setattr(entry, key, val)
        entry.save(update_fields=["target", "achievement"])


def nullify_empty_text_metrics(apps, schema_editor):
    """PostgreSQL cannot cast '' to numeric; clear blanks before AlterField."""
    if schema_editor.connection.vendor != "postgresql":
        return
    tables = (
        ("performance_performancegoal", ("target",)),
        ("performance_employeeperformancegoalentry", ("target", "achievement")),
    )
    with schema_editor.connection.cursor() as cursor:
        for table, columns in tables:
            for column in columns:
                cursor.execute(
                    f"ALTER TABLE {table} ALTER COLUMN {column} DROP NOT NULL"
                )
                cursor.execute(
                    f"UPDATE {table} SET {column} = NULL "
                    f"WHERE {column} IS NULL OR btrim({column}::text) = ''"
                )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0024_performancegoal_target"),
    ]

    operations = [
        migrations.RunPython(convert_goal_targets, noop),
        migrations.RunPython(nullify_empty_text_metrics, noop),
        migrations.AlterField(
            model_name="performancegoal",
            name="target",
            field=models.DecimalField(
                blank=True,
                decimal_places=4,
                help_text="Default numeric target for My KPI; employees fill achievement only.",
                max_digits=18,
                null=True,
                verbose_name="Target",
            ),
        ),
        migrations.RunPython(nullify_empty_text_metrics, noop),
        migrations.AlterField(
            model_name="employeeperformancegoalentry",
            name="target",
            field=models.DecimalField(
                blank=True,
                decimal_places=4,
                max_digits=18,
                null=True,
                verbose_name="Target",
            ),
        ),
        migrations.AlterField(
            model_name="employeeperformancegoalentry",
            name="achievement",
            field=models.DecimalField(
                blank=True,
                decimal_places=4,
                max_digits=18,
                null=True,
                verbose_name="Achievement",
            ),
        ),
        migrations.RunPython(convert_entry_metrics, noop),
    ]
