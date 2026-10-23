from django.db import migrations
from django.db.models import F

from apps.humancapital.models.structure_models import classify_movement

# Existing assignments: movement type from each employee's history (same rule as new rows),
# employment status from the employee's current flag (Regular -> Permanent). Only empty fields are filled.
# Rows without a position (blank leftovers) get no movement type and are not used as the "previous" assignment.


def backfill(apps, schema_editor):
    Assignment = apps.get_model("humancapital", "Assignment")
    rows = (Assignment.objects.filter(deleted=False, employee__isnull=False).select_related("position", "employee")
            .order_by("employee_id", F("effective").asc(nulls_first=True), "pk"))
    changed, previous, last_employee = [], None, None
    for row in rows:
        if row.employee_id != last_employee:
            previous, last_employee = None, row.employee_id
        current = {"level": row.position.level if row.position_id else None,
                   "organization_id": row.position.organization_id if row.position_id else None, "site_id": row.site_id}
        dirty = False
        if not row.movement_type and row.position_id:
            row.movement_type = classify_movement(previous, current)
            dirty = True
        if not row.employment_status:
            row.employment_status = "probation" if row.employee.employment_status == "probation" else "permanent"
            dirty = True
        if dirty:
            changed.append(row)
        if row.position_id:
            previous = dict(current, left_company=bool(row.termination_reason))
    Assignment.objects.bulk_update(changed, ["movement_type", "employment_status"], batch_size=500)


class Migration(migrations.Migration):

    dependencies = [
        ("humancapital", "0046_assignment_track_record"),
    ]

    operations = [
        migrations.RunPython(backfill, migrations.RunPython.noop),
    ]
