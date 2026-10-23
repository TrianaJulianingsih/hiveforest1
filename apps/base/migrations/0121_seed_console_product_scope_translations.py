from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Role form > Access Data: Business + Product scopes, applied on every page.
ENTRIES = [
    ("Limit which records this role's users see across HiveForest.", "Batasi data yang dapat dilihat pengguna peran ini di seluruh HiveForest."),
    ("Every page: data tied to these business units (CIBG, TMBG, ...).", "Semua halaman: data yang terkait dengan unit bisnis ini (CIBG, TMBG, ...)."),
    ("Every page: data tied to these product groups, subgroups and products.", "Semua halaman: data yang terkait dengan grup produk, subgrup, dan produk ini."),
    ("Ticking a group or subgroup also covers products added to it later.", "Mencentang grup atau subgrup juga mencakup produk yang ditambahkan kemudian."),
    ("Product", "Produk"),
    ("Subgroup", "Subgrup"),
    ("Products without subgroup", "Produk tanpa subgrup"),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0120_datapermission"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
