from django.db import migrations


def migrate_status_values(apps, schema_editor):
    """
    Migrate status values:
    - submitted -> review
    - approved  -> selesai
    - rejected  -> draft (fallback, bukan bagian flow baru)
    """
    BestEstimate = apps.get_model("bom", "BestEstimate")
    BestEstimate.objects.filter(status="submitted").update(status="review")
    BestEstimate.objects.filter(status="approved").update(status="selesai")
    BestEstimate.objects.filter(status="rejected").update(status="draft")


def reverse_migrate_status_values(apps, schema_editor):
    BestEstimate = apps.get_model("bom", "BestEstimate")
    BestEstimate.objects.filter(status="review").update(status="submitted")
    BestEstimate.objects.filter(status="selesai").update(status="approved")


class Migration(migrations.Migration):

    dependencies = [
        ("bom", "0009_update_cycle_target_import_help"),
    ]

    operations = [
        # 1. Migrate existing status data ke nilai baru
        migrations.RunPython(migrate_status_values, reverse_migrate_status_values),

        # 2. Hapus tabel BestEstimateLegacyInput (sudah tidak digunakan)
        migrations.DeleteModel(
            name="BestEstimateLegacyInput",
        ),

        # 3. Hapus permissions reject_bestestimate (tidak digunakan di flow baru)
        migrations.AlterModelOptions(
            name="bestestimate",
            options={
                "ordering": ["-period"],
                "permissions": (
                    ("submit_bestestimate", "Can submit best estimate"),
                    ("approve_bestestimate", "Can approve best estimate"),
                ),
                "verbose_name": "Best Estimate",
                "verbose_name_plural": "Best Estimates",
            },
        ),
    ]
