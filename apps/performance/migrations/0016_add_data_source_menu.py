from django.db import migrations


def add_data_source_menu(apps, schema_editor):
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

    MenuItem.objects.get_or_create(
        code="kpi-data-sources",
        defaults={
            "name": "Performance Data Sources",
            "application": app_obj,
            "parent": parent,
            "url": "/performance/kpi/data-sources/",
            "icon": "fas fa-database",
            "order": 7,
            "status": 1,
            "deleted": False,
        },
    )


def remove_data_source_menu(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(code="kpi-data-sources").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0015_performancedatasource"),
        ("cms", "0022_remove_applicationlist_shortname_ja"),
    ]

    operations = [
        migrations.RunPython(add_data_source_menu, remove_data_source_menu),
    ]
