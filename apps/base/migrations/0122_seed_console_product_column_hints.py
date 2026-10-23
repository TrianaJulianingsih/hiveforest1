from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Role form > Access Data > Product columns: hints before a group/subgroup is opened.
ENTRIES = [
    ("Select a group to see its subgroups.", "Pilih grup untuk melihat subgrupnya."),
    ("Select a subgroup to see its products.", "Pilih subgrup untuk melihat produknya."),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0121_seed_console_product_scope_translations"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
