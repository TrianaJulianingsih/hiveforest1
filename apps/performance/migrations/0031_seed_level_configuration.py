from decimal import Decimal

from django.db import migrations

BUSINESS_KPI_LEVELS = [
    # code, name, level_no, sort_order
    ("PDIR", "President Director", 1, 10),
    ("BODBUD", "BOD/BUD", 2, 20),
    ("COMM", "Commercial", 3, 30),
    ("NONCOMM", "Non Commercial", 4, 40),
]

# kpi_level_code -> {group_code_substring: bobot}
# Matches performance group code or name (case-insensitive contains).
KPI_LEVEL_GROUP_WEIGHTS = {
    "PDIR": {
        "REV": Decimal("30"),
        "REVENUE": Decimal("30"),
        "OP": Decimal("20"),
        "CASH": Decimal("10"),
        "CF": Decimal("10"),
        "PMS": Decimal("5"),
        "BENCH": Decimal("5"),
    },
    "BODBUD": {
        "REV": Decimal("30"),
        "REVENUE": Decimal("30"),
        "OP": Decimal("20"),
        "IDP": Decimal("5"),
        "SPICA": Decimal("5"),
    },
    "COMM": {
        "REV": Decimal("30"),
        "REVENUE": Decimal("30"),
        "OP": Decimal("20"),
        "IDP": Decimal("5"),
        "SPICA": Decimal("5"),
    },
    "NONCOMM": {
        "REV": Decimal("15"),
        "REVENUE": Decimal("15"),
        "OP": Decimal("20"),
        "IDP": Decimal("5"),
        "SPICA": Decimal("5"),
    },
}

# employee_level_code -> (kpi_weight, spica_weight)
PA_WEIGHTS = {
    "VP": (Decimal("90"), Decimal("10")),
    "DIR": (Decimal("90"), Decimal("10")),
    "GM": (Decimal("80"), Decimal("20")),
    "SMGR": (Decimal("80"), Decimal("20")),
    "MGR": (Decimal("70"), Decimal("30")),
    "ASST": (Decimal("70"), Decimal("30")),
    "SSUP": (Decimal("70"), Decimal("30")),
    "SUP": (Decimal("70"), Decimal("30")),
    "JSUP": (Decimal("70"), Decimal("30")),
    "SSTF": (Decimal("70"), Decimal("30")),
    "JSTF": (Decimal("70"), Decimal("30")),
    "STF": (Decimal("70"), Decimal("30")),
}

# employee_level_code -> kpi_level_code
KPI_MAPPINGS = {
    "VP": "PDIR",
    "DIR": "BODBUD",
    "GM": "COMM",
    "SMGR": "COMM",
    "MGR": "COMM",
    "ASST": "NONCOMM",
    "SSUP": "NONCOMM",
    "SUP": "NONCOMM",
    "JSUP": "NONCOMM",
    "SSTF": "NONCOMM",
    "JSTF": "NONCOMM",
    "STF": "NONCOMM",
}


def _match_group(group, token):
    token = token.upper()
    code = (group.code or "").upper()
    name = (group.name or "").upper()
    return token in code or token in name


def seed_level_configuration(apps, schema_editor):
    KpiLevel = apps.get_model("performance", "KpiLevel")
    EmployeeLevel = apps.get_model("humancapital", "EmployeeLevel")
    EmployeeLevelKpiMapping = apps.get_model("performance", "EmployeeLevelKpiMapping")
    EmployeeLevelPaWeight = apps.get_model("performance", "EmployeeLevelPaWeight")
    KpiLevelGroupWeight = apps.get_model("performance", "KpiLevelGroupWeight")
    PerformanceGroup = apps.get_model("performance", "PerformanceGroup")

    kpi_by_code = {}
    for code, name, level_no, sort_order in BUSINESS_KPI_LEVELS:
        obj, _ = KpiLevel.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "level_no": level_no,
                "sort_order": sort_order,
                "status": 1,
                "deleted": False,
            },
        )
        kpi_by_code[code] = obj

    groups = list(
        PerformanceGroup.objects.filter(deleted=False, status=1).select_related("performance_model")
    )
    for kpi_code, weight_map in KPI_LEVEL_GROUP_WEIGHTS.items():
        kpi_level = kpi_by_code.get(kpi_code)
        if not kpi_level:
            continue
        for token, bobot in weight_map.items():
            matched = [g for g in groups if _match_group(g, token)]
            for group in matched:
                KpiLevelGroupWeight.objects.update_or_create(
                    kpi_level_id=kpi_level.pk,
                    performance_group_id=group.pk,
                    defaults={
                        "bobot": bobot,
                        "name": f"{kpi_level.name} / {group.code}",
                        "status": 1,
                        "deleted": False,
                    },
                )

    for emp_code, (kpi_pct, spica_pct) in PA_WEIGHTS.items():
        emp_level = EmployeeLevel.objects.filter(code=emp_code).first()
        if not emp_level:
            continue
        EmployeeLevelPaWeight.objects.update_or_create(
            employee_level_id=emp_level.pk,
            defaults={
                "kpi_weight": kpi_pct,
                "spica_weight": spica_pct,
                "name": f"{emp_level.name} PA Weight",
                "status": 1,
                "deleted": False,
            },
        )

    for emp_code, kpi_code in KPI_MAPPINGS.items():
        emp_level = EmployeeLevel.objects.filter(code=emp_code).first()
        kpi_level = kpi_by_code.get(kpi_code)
        if not emp_level or not kpi_level:
            continue
        EmployeeLevelKpiMapping.objects.update_or_create(
            employee_level_id=emp_level.pk,
            defaults={
                "kpi_level_id": kpi_level.pk,
                "name": f"{emp_level.name} → {kpi_level.name}",
                "status": 1,
                "deleted": False,
            },
        )


def unseed_level_configuration(apps, schema_editor):
    KpiLevel = apps.get_model("performance", "KpiLevel")
    codes = [row[0] for row in BUSINESS_KPI_LEVELS]
    KpiLevel.objects.filter(code__in=codes).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("performance", "0030_kpi_level_weights"),
        ("humancapital", "0037_employee_employee_level"),
    ]

    operations = [
        migrations.RunPython(seed_level_configuration, unseed_level_configuration),
    ]
