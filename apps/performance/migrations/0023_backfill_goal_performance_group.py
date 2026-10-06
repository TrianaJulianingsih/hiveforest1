from django.db import migrations


def backfill_group_from_data_source(apps, schema_editor):
    PerformanceGoal = apps.get_model("performance", "PerformanceGoal")
    for goal in PerformanceGoal.objects.filter(
        performance_group__isnull=True,
        data_source__isnull=False,
    ).select_related("data_source"):
        if goal.data_source_id and goal.data_source.performance_group_id:
            goal.performance_group_id = goal.data_source.performance_group_id
            goal.save(update_fields=["performance_group_id"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0022_performancegoal_performance_group"),
    ]

    operations = [
        migrations.RunPython(backfill_group_from_data_source, noop),
    ]
