import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('humancapital', '0036_seed_employee_levels'),
    ]

    operations = [
        migrations.AddField(
            model_name='employee',
            name='employee_level',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='employees',
                to='humancapital.employeelevel',
                verbose_name='Employee Level',
            ),
        ),
    ]
