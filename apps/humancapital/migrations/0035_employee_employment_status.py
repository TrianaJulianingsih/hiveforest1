from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('humancapital', '0034_alter_assignment_slug_alter_assignment_uat_and_more'),
        # Forces this to always run after 0040_employee_employment_status
        # (otherwise independent-branch ordering isn't guaranteed), so that
        # migration - not this one - is always the one that actually adds
        # the column for real.
        ('humancapital', '0040_employee_employment_status'),
    ]

    operations = [
        # The same field is already added, for real, by the parallel
        # 0040_employee_employment_status branch - both branches feed into
        # a later merge migration, so applying this one for real too would
        # try to add the column twice. State-only keeps the graph/state
        # consistent without re-issuing the ALTER TABLE.
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='employee',
                    name='employment_status',
                    field=models.CharField(
                        choices=[('regular', 'Regular'), ('probation', 'Probation')],
                        default='regular',
                        max_length=12,
                        verbose_name='Employment status',
                    ),
                ),
            ],
            database_operations=[],
        ),
    ]
