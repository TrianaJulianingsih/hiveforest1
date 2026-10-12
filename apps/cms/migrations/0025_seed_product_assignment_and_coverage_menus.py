from django.db import migrations


MENU_DEFINITIONS = (
    {
        "code": "CMS-MENU-SM-PA",
        "name": "Product Assignment",
        "initial": "PA",
        "shortname": "Product Assignment",
        "url": "/sales/territory/product-assignment/",
        "icon": "nav-icon fas fa-boxes",
        "order": 3,
    },
    {
        "code": "CMS-MENU-SM-CO",
        "name": "Coverage Overview",
        "initial": "CO",
        "shortname": "Coverage Overview",
        "url": "/sales/territory/coverage-overview/",
        "icon": "nav-icon fas fa-chart-pie",
        "order": 4,
    },
)


def seed_menus(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    CMSPermission = apps.get_model("base", "CMSPermission")

    territory_menu = MenuItem.objects.filter(code="CMS-MENU-SM-TA").first()
    if territory_menu is None:
        return

    new_menus = []
    for definition in MENU_DEFINITIONS:
        menu = MenuItem.objects.filter(code=definition["code"]).first()
        if menu is None:
            menu = MenuItem(code=definition["code"])
        for field, value in definition.items():
            setattr(menu, field, value)
        menu.application_id = territory_menu.application_id
        menu.module_id = territory_menu.module_id
        menu.parent_id = territory_menu.parent_id
        menu.status = 1
        menu.deleted = False
        menu.save()
        new_menus.append(menu)

    for permission in CMSPermission.objects.filter(menu=territory_menu).distinct():
        permission.menu.add(*new_menus)


def remove_menus(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(
        code__in=[definition["code"] for definition in MENU_DEFINITIONS]
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("base", "0105_merge_20260820_1146"),
        ("cms", "0024_merge_20260820_1146"),
    ]

    operations = [
        migrations.RunPython(seed_menus, remove_menus),
    ]
