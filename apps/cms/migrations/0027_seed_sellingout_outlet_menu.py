from django.db import migrations


MENU_CODE = "CMS-MENU-SM-OUT"


def seed_outlet_menu(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    report_menu = (
        MenuItem.objects.filter(code="CMS-MENU-SM-SR").first()
        or MenuItem.objects.filter(url="/sales/reports/selling-out").first()
    )
    if report_menu is None:
        return

    menu = MenuItem.objects.filter(code=MENU_CODE).first() or MenuItem(code=MENU_CODE)
    menu.name = "Outlet"
    menu.initial = "OUT"
    menu.shortname = "Outlet"
    menu.application_id = report_menu.application_id
    menu.module_id = report_menu.module_id
    menu.parent_id = report_menu.parent_id
    menu.url = "/sales/selling-out/missing-customers/"
    menu.icon = "nav-icon fas fa-store"
    menu.order = report_menu.order + 1
    menu.status = 1
    menu.deleted = False
    menu.save()


def remove_outlet_menu(apps, schema_editor):
    apps.get_model("cms", "MenuItem").objects.filter(code=MENU_CODE).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("cms", "0026_merge_20260918_1353"),
        ("sales", "0106_sellingout_customer_index"),
    ]

    operations = [migrations.RunPython(seed_outlet_menu, remove_outlet_menu)]
