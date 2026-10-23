from django.db import migrations

# Sidebar: "Organization Management" link under Human Capital, between Home and the module dropdowns.
# Nothing is removed. It is granted to every role that can already open an Organization Module menu,
# so who sees it stays the same as today (roles with "all menus" see it anyway).
CONSOLE_URL = "/humancapital/orgm/"
CODE = "CMS-MENU-HCD-ORGM"


def add_link(apps, schema_editor):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")
    CMSPermission = apps.get_model("base", "CMSPermission")

    app = ApplicationList.objects.filter(code="HC").first()
    if not app or MenuItem.objects.filter(code=CODE).exists():
        return
    item = MenuItem.objects.create(
        application=app, module=None, parent=None, name="Organization Management", shortname="Organization Management",
        initial="ORGM", code=CODE, url=CONSOLE_URL, icon="fas fa-sitemap menu-icon", order=1, status=1,
    )
    org_module = ModuleList.objects.filter(code="HC-ORG").first()
    if org_module:
        for perm in CMSPermission.objects.filter(menu__module=org_module).distinct():
            perm.menu.add(item)


def remove_link(apps, schema_editor):
    apps.get_model("cms", "MenuItem").objects.filter(code=CODE).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0031_user_access_direct_link"),
        ("base", "0124_seed_console_role_apply"),
    ]

    operations = [
        migrations.RunPython(add_link, remove_link),
    ]
