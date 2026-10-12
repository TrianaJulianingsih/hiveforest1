from django.db import migrations


def add_kpi_level_menus(apps, schema_editor):
    ApplicationList = apps.get_model('cms', 'ApplicationList')
    MenuItem = apps.get_model('cms', 'MenuItem')

    app_obj = (
        ApplicationList.objects.filter(code__icontains='HC').first()
        or ApplicationList.objects.filter(name__icontains='human').first()
        or ApplicationList.objects.order_by('pk').first()
    )
    parent = MenuItem.objects.filter(code='kpi-menu').first()
    if not app_obj or not parent:
        return

    items = [
        (
            'kpi-levels',
            'KPI Levels',
            '/admin/performance/kpilevel/',
            'fas fa-layer-group',
            15,
        ),
        (
            'kpi-level-mapping',
            'Level Mapping',
            '/admin/performance/employeelevelkpimapping/',
            'fas fa-exchange-alt',
            16,
        ),
    ]
    for code, name, url, icon, order in items:
        MenuItem.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'application': app_obj,
                'parent': parent,
                'url': url,
                'icon': icon,
                'order': order,
                'status': 1,
                'deleted': False,
            },
        )


def remove_kpi_level_menus(apps, schema_editor):
    MenuItem = apps.get_model('cms', 'MenuItem')
    MenuItem.objects.filter(code__in=['kpi-levels', 'kpi-level-mapping']).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('performance', '0028_seed_kpi_levels'),
        ('cms', '0022_remove_applicationlist_shortname_ja'),
    ]

    operations = [
        migrations.RunPython(add_kpi_level_menus, remove_kpi_level_menus),
    ]
