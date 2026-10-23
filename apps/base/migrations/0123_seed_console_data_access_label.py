from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Role form / detail: "Access Data" panel renamed to "Data Access".
ENTRIES = [
    ("Data Access", "Akses Data"),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0122_seed_console_product_column_hints"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
