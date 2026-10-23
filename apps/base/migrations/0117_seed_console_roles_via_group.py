from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Users list Roles column (direct vs inherited from a work group) and Role form panel toggles.
ENTRIES = [
    ("Assigned directly, also via {groups}", "Ditetapkan langsung, juga melalui {groups}"),
    ("via {group}", "melalui {group}"),
    ("via {group} +{n}", "melalui {group} +{n}"),
    ("Via work group: {groups}", "Melalui grup kerja: {groups}"),
    # Role form: fold the Functional Group / Access panels
    ("Expand", "Buka"),
    ("Collapse", "Tutup"),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0116_seed_console_access_translations"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
