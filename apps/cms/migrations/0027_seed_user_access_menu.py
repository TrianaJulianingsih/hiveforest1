from django.db import migrations


def seed_user_access(apps, schema_editor):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    base_app = ApplicationList.objects.filter(shortname="Base").first()
    if not base_app:
        return

    module, _created = ModuleList.objects.get_or_create(
        application=base_app,
        initial="UAC",
        defaults={
            "name": "User Access",
            "shortname": "User Access",
            "code": f"{base_app.code}-UAC",
            "icon": "fas fa-user-shield",
            "order": 1,
            "status": 1,
        },
    )

    MenuItem.objects.get_or_create(
        application=base_app,
        module=module,
        initial="ROLES",
        defaults={
            "name": "Roles",
            "shortname": "Roles",
            "code": f"{module.code}-ROLES",
            "icon": "fas fa-user-tag",
            "url": "/base/roles/",
            "order": 0,
            "status": 1,
        },
    )


def unseed_user_access(apps, schema_editor):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    base_app = ApplicationList.objects.filter(shortname="Base").first()
    if not base_app:
        return

    module = ModuleList.objects.filter(application=base_app, initial="UAC").first()
    if module:
        MenuItem.objects.filter(module=module).delete()
        module.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0026_merge_20260918_1353"),
    ]

    operations = [
        migrations.RunPython(seed_user_access, unseed_user_access),
    ]
