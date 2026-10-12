from django.db import migrations


def add_goal_menu(apps, schema_editor):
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
        code="kpi-goals",
        defaults={
            "name": "Performance Goals",
            "application": app_obj,
            "parent": parent,
            "url": "/performance/kpi/goals/",
            "icon": "fas fa-bullseye",
            "order": 8,
            "status": 1,
            "deleted": False,
        },
    )


def remove_goal_menu(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(code="kpi-goals").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0017_performancegoal"),
        ("cms", "0022_remove_applicationlist_shortname_ja"),
    ]

    operations = [
        migrations.RunPython(add_goal_menu, remove_goal_menu),
    ]
