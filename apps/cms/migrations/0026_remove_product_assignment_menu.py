from django.db import migrations


def remove_product_assignment_menu(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(code="CMS-MENU-SM-PA").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0025_seed_product_assignment_and_coverage_menus"),
    ]

    operations = [
        migrations.RunPython(
            remove_product_assignment_menu,
            migrations.RunPython.noop,
        ),
    ]
