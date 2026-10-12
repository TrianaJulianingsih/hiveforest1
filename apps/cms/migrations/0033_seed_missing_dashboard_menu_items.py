from django.db import migrations

# Each of these menu items exists on the team's real dev database but was
# created directly through the admin UI rather than through a migration, so
# none of them were ever captured in migration history and all got lost
# when this local database was reset for the upstream merge. Field values
# (including the module/application each belongs to, resolved by code
# rather than id since the two databases don't share primary keys) mirror
# dev-hiveforest.otsuka.co.id exactly.
MENU_ITEMS = [
    {
        "code": "BO900", "name": "Distribution Dashboard", "initial": "DistDash",
        "shortname": "Distribution", "icon": "fas fa-chart-line menu-icon",
        "url": "/bom/bi/dashboard/distribution", "order": 0, "iframe_url": None,
        "app_code": None, "mod_code": "BO-Dash",
    },
    {
        "code": "BO901", "name": "Stock Dashboard", "initial": "StockDash",
        "shortname": "Stock", "icon": "fas fa-chart-line menu-icon",
        "url": "/bom/bi/dashboard/stock", "order": 0, "iframe_url": None,
        "app_code": None, "mod_code": "BO-Dash",
    },
    {
        "code": "BO906-RM", "name": "Best Estimate RM Review", "initial": "BE RM",
        "shortname": "BE RM Review", "icon": "fas fa-clipboard-check menu-icon",
        "url": "/bom/best-estimate/rm-view/", "order": 7, "iframe_url": None,
        "app_code": "BO", "mod_code": "BO-Freight Cost",
    },
    {
        "code": "CMS-MENU-HCD-HM", "name": "HCD MRDP", "initial": "MRDP",
        "shortname": "HCD MRDP", "icon": "fas fa-chart-line menu-icon",
        "url": "/cms/dashboard_views/?menu=HCDMRDP", "order": 1,
        "iframe_url": "https://app.powerbi.com/view?r=eyJrIjoiNjVkOTgzZjctNWEzOS00NzlkLTgwYmUtZGY3MTlhYzYyOTM1IiwidCI6IjhiYTkzMWVjLTQwZDUtNDQwNi1hOGE3LTcyMDZmODRkYmQ1ZCIsImMiOjEwfQ%3D%3D",
        "app_code": "HC", "mod_code": "HC-HCRDash",
    },
    {
        "code": "CMS-MENU-SM-CO", "name": "Coverage Overview", "initial": "CO",
        "shortname": "Coverage Overview", "icon": "nav-icon fas fa-chart-pie",
        "url": "/sales/territory/coverage-overview/", "order": 4, "iframe_url": None,
        "app_code": "SM", "mod_code": "SM-Territories",
    },
    {
        "code": "CMS-MENU-SM-OUT", "name": "Outlet", "initial": "OUT",
        "shortname": "Outlet", "icon": "nav-icon fas fa-store",
        "url": "/sales/selling-out/missing-customers/", "order": 1, "iframe_url": None,
        "app_code": "SM", "mod_code": "SM-SellOut",
    },
    {
        "code": "CR100", "name": "Hospital Profile Dashboard", "initial": "HSPDash",
        "shortname": "Hospital Profile", "icon": "fas fa-chart-line menu-icon",
        "url": "/crm/bi/dashboard/hospital", "order": 0, "iframe_url": None,
        "app_code": "CR", "mod_code": "CR-HOSP",
    },
    {
        "code": "CR200", "name": "Doctor Dashboard", "initial": "DocDash",
        "shortname": "Doctor Profile", "icon": "fas fa-chart-line menu-icon",
        "url": "/crm/bi/dashboard/doctor", "order": 0, "iframe_url": None,
        "app_code": "CR", "mod_code": "CR-DOCT",
    },
    {
        "code": "CR300", "name": "KAM Activity Dashboard", "initial": "KAMDash",
        "shortname": "KAM Activities", "icon": "fas fa-chart-line menu-icon",
        "url": "/crm/bi/dashboard/kamactivity", "order": 0, "iframe_url": None,
        "app_code": None, "mod_code": "CR-KAM",
    },
    {
        "code": "FA100", "name": "AR Balance Dashboard", "initial": "AR Balance",
        "shortname": "AR Balance", "icon": "fas fa-chart-line menu-icon",
        "url": "/finance/bi/dashboard/arbalance", "order": 0, "iframe_url": "",
        "app_code": None, "mod_code": "FA-FADash",
    },
    {
        "code": "HCDDemograph", "name": "HCD Demography", "initial": "HCDDemograph",
        "shortname": "Demography", "icon": "fas fa-chart-line menu-icon",
        "url": "/cms/dashboard_views/?menu=HCDDemograph", "order": 0,
        "iframe_url": "https://app.powerbi.com/view?r=eyJrIjoiZGJjNzI4MzMtN2IxYy00YmI3LTg4ZGMtY2YxNjExYzBjNWU3IiwidCI6IjhiYTkzMWVjLTQwZDUtNDQwNi1hOGE3LTcyMDZmODRkYmQ1ZCIsImMiOjEwfQ%3D%3D",
        "app_code": "HC", "mod_code": "HC-HCRDash",
    },
    {
        "code": "SC105", "name": "Purchase Orders", "initial": "PO",
        "shortname": "Purchase Orders", "icon": "nav-icon fas fa-file-invoice-dollar",
        "url": "/supplychain/purchase-orders/", "order": 5, "iframe_url": "",
        "app_code": "SC", "mod_code": "SC-Dist",
    },
    {
        "code": "SM900", "name": "Sales Dashboard", "initial": "SalesDash",
        "shortname": "Sales", "icon": "fas fa-chart-line menu-icon",
        "url": "/sales/bi/dashboard/sales", "order": 0, "iframe_url": None,
        "app_code": None, "mod_code": "SM-SellOut",
    },
    {
        "code": "SM901", "name": "Ecatalog Dashboard", "initial": "EcatDash",
        "shortname": "Ecatalog", "icon": "fas fa-chart-line menu-icon",
        "url": "/sales/bi/dashboard/ecatalog", "order": 0, "iframe_url": None,
        "app_code": None, "mod_code": "SM-SellOut",
    },
]


def seed_menu_items(apps, schema_editor):
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    for item in MENU_ITEMS:
        app = (
            ApplicationList.objects.filter(code=item["app_code"]).first()
            if item["app_code"]
            else None
        )
        module = ModuleList.objects.filter(code=item["mod_code"]).first()
        if module is None:
            # Module doesn't exist locally either - skip rather than create
            # a menu item with a dangling module reference.
            continue

        MenuItem.objects.get_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "initial": item["initial"],
                "shortname": item["shortname"],
                "icon": item["icon"],
                "url": item["url"],
                "order": item["order"],
                "iframe_url": item["iframe_url"],
                "application": app,
                "module": module,
                "status": 1,
                "deleted": False,
            },
        )


def remove_menu_items(apps, schema_editor):
    MenuItem = apps.get_model("cms", "MenuItem")
    MenuItem.objects.filter(code__in=[item["code"] for item in MENU_ITEMS]).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("cms", "0032_seed_user_access_module_and_roles_menu"),
    ]

    operations = [
        migrations.RunPython(seed_menu_items, remove_menu_items),
    ]
