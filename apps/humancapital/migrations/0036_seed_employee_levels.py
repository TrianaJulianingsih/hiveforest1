from django.db import migrations

DEFAULT_LEVELS = [
  # (code, name, initial, shortname, sort_rank)
    ('STF', 'Staff', 'Staff', 'Staff', 10),
    ('JSTF', 'Junior Staff', 'Jr Staff', 'Jr Staff', 20),
    ('SSTF', 'Senior Staff', 'Sr Staff', 'Sr Staff', 30),
    ('JSUP', 'Junior Supervisor', 'Jr Supv', 'Jr Supv', 40),
    ('SUP', 'Supervisor', 'Supervisor', 'Supervisor', 50),
    ('SSUP', 'Senior Supervisor', 'Sr Supv', 'Sr Supv', 60),
    ('ASST', 'Assistant Manager', 'Asst Mgr', 'Asst Mgr', 70),
    ('MGR', 'Manager', 'Manager', 'Manager', 80),
    ('SMGR', 'Senior Manager', 'Sr Mgr', 'Sr Mgr', 90),
    ('GM', 'General Manager', 'GM', 'GM', 100),
    ('DIR', 'Director', 'Director', 'Director', 110),
    ('VP', 'Vice President', 'VP', 'VP', 120),
]


def seed_employee_levels(apps, schema_editor):
    EmployeeLevel = apps.get_model('humancapital', 'EmployeeLevel')
    for code, name, initial, shortname, sort_rank in DEFAULT_LEVELS:
        EmployeeLevel.objects.get_or_create(
            code=code,
            defaults={
                'name': name,
                'initial': initial,
                'shortname': shortname,
                'sort_rank': sort_rank,
                'status': 1,
                'deleted': False,
            },
        )


def unseed_employee_levels(apps, schema_editor):
    EmployeeLevel = apps.get_model('humancapital', 'EmployeeLevel')
    codes = [row[0] for row in DEFAULT_LEVELS]
    EmployeeLevel.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('humancapital', '0035_employeelevel'),
    ]

    operations = [
        migrations.RunPython(seed_employee_levels, unseed_employee_levels),
    ]
