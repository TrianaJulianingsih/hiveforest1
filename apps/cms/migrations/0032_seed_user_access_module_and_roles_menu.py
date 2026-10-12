from django.db import migrations


def seed_user_access(apps, schema_editor):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    base_app = ApplicationList.objects.filter(name="Base Application").first()
    if not base_app:
        return

    module, _ = ModuleList.objects.get_or_create(
        code="BA-UAC",
        defaults={
            "name": "User Access",
            "initial": "UAC",
            "shortname": "User Access",
            "icon": "fas fa-user-shield",
            "application": base_app,
            "order": 1,
            "status": 1,
            "deleted": False,
        },
    )

    MenuItem.objects.get_or_create(
        code="BA-UAC-ROLES",
        defaults={
            "name": "Roles",
            "initial": "ROLES",
            "shortname": "Roles",
            "application": base_app,
            "module": module,
            "icon": "fas fa-user-tag",
            "url": "/base/roles/",
            "order": 0,
            "status": 1,
            "deleted": False,
        },
    )


def remove_user_access(apps, schema_editor):
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    MenuItem.objects.filter(code="BA-UAC-ROLES").delete()
    ModuleList.objects.filter(code="BA-UAC").delete()


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0031_disable_key_account_and_market_modules"),
    ]

    operations = [
        # The "User Access" module (Roles link) exists on the team's real
        # dev database but was created directly through the admin UI rather
        # than through a migration, so it was never captured in any
        # migration history and got lost when this local database was
        # reset. Mirrors cms/app_managers/module_managers exactly as they
        # exist on dev-hiveforest.
        migrations.RunPython(seed_user_access, remove_user_access),
    ]
