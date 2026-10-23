from django.db import migrations

CODE = "CMS-MENU-SM-OUT"
OLD_URL = "/sales/selling-out/missing-customers/"
NEW_URL = "/sales/territory/missing-customers/"


def move_to_territory(apps, schema_editor):
    apps.get_model("cms", "MenuItem").objects.filter(code=CODE, url=OLD_URL).update(url=NEW_URL)


def move_back(apps, schema_editor):
    apps.get_model("cms", "MenuItem").objects.filter(code=CODE, url=NEW_URL).update(url=OLD_URL)


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0032_organization_management_link"),
    ]

    operations = [
        migrations.RunPython(move_to_territory, move_back),
    ]
