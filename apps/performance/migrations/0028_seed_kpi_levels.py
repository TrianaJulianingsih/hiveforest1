from django.db import migrations

DEFAULT_KPI_LEVELS = [
    # (code, name, level_no, sort_order)
    ('L1', 'KPI Level 1', 1, 10),
    ('L2', 'KPI Level 2', 2, 20),
    ('L3', 'KPI Level 3', 3, 30),
    ('L4', 'KPI Level 4', 4, 40),
    ('L5', 'KPI Level 5', 5, 50),
]

# employee_level_code -> kpi_level_code
DEFAULT_MAPPINGS = {
    'STF': 'L1',
    'JSTF': 'L1',
    'SSTF': 'L1',
    'JSUP': 'L2',
    'SUP': 'L2',
    'SSUP': 'L2',
    'ASST': 'L3',
    'MGR': 'L3',
    'SMGR': 'L3',
    'GM': 'L4',
    'DIR': 'L4',
    'VP': 'L5',
}


def seed_kpi_levels(apps, schema_editor):
    KpiLevel = apps.get_model('performance', 'KpiLevel')
    EmployeeLevel = apps.get_model('humancapital', 'EmployeeLevel')
    EmployeeLevelKpiMapping = apps.get_model('performance', 'EmployeeLevelKpiMapping')

    kpi_by_code = {}
    for code, name, level_no, sort_order in DEFAULT_KPI_LEVELS:
        obj, _ = KpiLevel.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'level_no': level_no,
                'sort_order': sort_order,
                'status': 1,
                'deleted': False,
            },
        )
        kpi_by_code[code] = obj

    for emp_code, kpi_code in DEFAULT_MAPPINGS.items():
        emp_level = EmployeeLevel.objects.filter(code=emp_code).first()
        kpi_level = kpi_by_code.get(kpi_code)
        if not emp_level or not kpi_level:
            continue
        EmployeeLevelKpiMapping.objects.get_or_create(
            employee_level_id=emp_level.pk,
            defaults={
                'kpi_level_id': kpi_level.pk,
                'name': f'{emp_level.name} → {kpi_level.name}',
                'status': 1,
                'deleted': False,
            },
        )


def unseed_kpi_levels(apps, schema_editor):
    KpiLevel = apps.get_model('performance', 'KpiLevel')
    EmployeeLevelKpiMapping = apps.get_model('performance', 'EmployeeLevelKpiMapping')
    codes = [row[0] for row in DEFAULT_KPI_LEVELS]
    EmployeeLevelKpiMapping.objects.filter(kpi_level__code__in=codes).delete()
    KpiLevel.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('performance', '0027_kpi_level'),
        ('humancapital', '0036_seed_employee_levels'),
    ]

    operations = [
        migrations.RunPython(seed_kpi_levels, unseed_kpi_levels),
    ]
