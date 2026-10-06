from django.db import migrations


def add_my_kpi_menu(apps, schema_editor):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    MenuItem = apps.get_model("cms", "MenuItem")

    app_obj = (
        ApplicationList.objects.filter(code__icontains="HC").first()
        or ApplicationList.objects.filter(name__icontains="human").first()
        or ApplicationList.objects.order_by("pk").first()
    )
    parent = MenuItem.objects.filter(code="kpi-menu").first()
    if not app_obj or not parent:
        return

    MenuItem.objects.update_or_create(
        code="kpi-my",
        defaults={
            "name": "My KPI",
            "application": app_obj,
            "parent": parent,
            "url": "/performance/kpi/my/",
            "icon": "fas fa-clipboard-list",
            "order": 2,
            "status": 1,
            "deleted": False,
        },
    )


def remove_my_kpi_menu(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(code="kpi-my").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0020_employeeperformancegoalentry"),
        ("cms", "0022_remove_applicationlist_shortname_ja"),
    ]

    operations = [
        migrations.RunPython(add_my_kpi_menu, remove_my_kpi_menu),
    ]
