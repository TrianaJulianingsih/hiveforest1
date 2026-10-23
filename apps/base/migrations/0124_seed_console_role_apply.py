from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Role form: "Apply" saves and stays on the form.
ENTRIES = [
    ("Apply", "Terapkan"),
    ("Changes applied.", "Perubahan diterapkan."),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0123_seed_console_data_access_label"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
