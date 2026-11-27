# Generated for seeding drug substance suppliers into base_company

from django.db import migrations
from django.utils.text import slugify

# (code, legal name, shortname as written by RA)
SUPPLIERS = [
    ("AJICO", "Ajinomoto Co., Inc.", "Ajinomoto Co"),
    ("AJINO", "Ajinomoto Health & Nutrition North America, Inc.", "Ajinomoto North America"),
    ("CFL", "CFL", "CFL"),
    ("DANSA", "Dansk Salt A/S", "Dansk Salt"),
    ("EVO", "Evonik", "Evonik"),
    ("EVORE", "Evonik Rexim S.A.S.", "Evonik Rexim"),
    ("EVOSA", "Evonik SAS", "Evonik SAS"),
    ("GDM", "GDM", "GDM"),
    ("KS", "K+S Minerals and Agriculture GmbH", "K+S"),
    ("KYO", "Kyowa Hakko Bio Co., Ltd.", "Kyowa"),
    ("LUO", "Luoyang", "Luoyang"),
    ("MER", "Merck", "Merck"),
    ("MERKG", "Merck KGaA", "Merck KGAA"),
    ("NIP", "Nippon", "Nippon"),
    ("PUR", "Purac Biochem B.V.", "Purac"),
    ("ROQ", "Roquette Freres", "Roquette"),
    ("SHA", "Shanghai", "Shanghai"),
    ("SHAKY", "Shanghai Kyowa Amino Acid Co., Ltd.", "Shanghai Kyowa"),
    ("TKD", "TKDI", "TKDI"),
    ("UNI", "Unichem", "Unichem"),
    ("VAL", "Valdepharm", "Valdepharm"),
    ("WEI", "weifang", "weifang"),
]


def seed_suppliers(apps, schema_editor):
    Company = apps.get_model("base", "Company")
    for code, name, shortname in SUPPLIERS:
        if Company.objects.filter(shortname__iexact=shortname, deleted=False).exists():
            continue
        Company.objects.create(code=code, name=name, shortname=shortname, initial="", slug=slugify(shortname))


def reverse_seed(apps, schema_editor):
    Company = apps.get_model("base", "Company")
    Company.objects.filter(shortname__in=[s[2] for s in SUPPLIERS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0007_seed_ra_base_data"),
    ]

    operations = [
        migrations.RunPython(seed_suppliers, reverse_code=reverse_seed),
    ]
