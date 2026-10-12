from django.db import migrations

# Sidebar: "User Access" becomes one direct link instead of a dropdown holding "Roles".
# Modules have no url field, so the existing Roles menu item (and every role's access to it)
# is reused as an app-level link, and the now-empty module is switched off - nothing is deleted.
CONSOLE_URL = "/base/users/"


def to_direct_link(apps, schema_editor):
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    module = ModuleList.objects.filter(initial="UAC", application__shortname="Base").first()
    if not module:
        return
    MenuItem.objects.filter(module=module, initial="ROLES").update(
        module=None, name="User Access", shortname="User Access", url=CONSOLE_URL, icon=module.icon,
    )
    ModuleList.objects.filter(pk=module.pk).update(status=0)


def to_dropdown(apps, schema_editor):
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    module = ModuleList.objects.filter(initial="UAC", application__shortname="Base").first()
    if not module:
        return
    MenuItem.objects.filter(application=module.application, module=None, initial="ROLES", url=CONSOLE_URL).update(
        module=module, name="Roles", shortname="Roles", url="/base/roles/", icon="fas fa-user-tag",
    )
    ModuleList.objects.filter(pk=module.pk).update(status=1)


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0030_merge_20261005_1620"),
    ]

    operations = [
        migrations.RunPython(to_direct_link, to_dropdown),
    ]
