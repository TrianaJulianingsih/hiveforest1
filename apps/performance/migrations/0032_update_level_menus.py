from django.db import migrations


def update_level_menus(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")

    updates = {
        "kpi-levels": "/performance/kpi/kpi-levels/",
        "kpi-level-mapping": "/performance/kpi/level-mapping/",
    }
    for code, url in updates.items():
        MenuItem.objects.filter(code=code).update(url=url)

    ApplicationList = apps.get_model("cms", "ApplicationList")
    app_obj = (
        ApplicationList.objects.filter(code__icontains="HC").first()
        or ApplicationList.objects.filter(name__icontains="human").first()
        or ApplicationList.objects.order_by("pk").first()
    )
    parent = MenuItem.objects.filter(code="kpi-menu").first()
    if not app_obj or not parent:
        return

    MenuItem.objects.get_or_create(
        code="kpi-pa-weights",
        defaults={
            "name": "PA Overall Weights",
            "application": app_obj,
            "parent": parent,
            "url": "/performance/kpi/pa-weights/",
            "icon": "fas fa-balance-scale",
            "order": 17,
            "status": 1,
            "deleted": False,
        },
    )


def revert_level_menus(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(code="kpi-pa-weights").delete()
    MenuItem.objects.filter(code="kpi-levels").update(url="/admin/performance/kpilevel/")
    MenuItem.objects.filter(code="kpi-level-mapping").update(
        url="/admin/performance/employeelevelkpimapping/"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0031_seed_level_configuration"),
        ("cms", "0022_remove_applicationlist_shortname_ja"),
    ]

    operations = [
        migrations.RunPython(update_level_menus, revert_level_menus),
    ]
