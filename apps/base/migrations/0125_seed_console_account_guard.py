from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# User Access: messages for accounts that can't be changed (own account, superusers).
ENTRIES = [
    ("Only a superuser can change a superuser account.", "Hanya superuser yang dapat mengubah akun superuser."),
    ("You can't do this to your own account.", "Anda tidak dapat melakukan ini pada akun Anda sendiri."),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0124_seed_console_role_apply"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
