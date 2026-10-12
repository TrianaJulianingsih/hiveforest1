from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0046_alter_kamvisitplanitem_unique_together'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='kamvisitplan',
            unique_together=set(),
        ),
        migrations.AddConstraint(
            model_name='kamvisitplan',
            constraint=models.UniqueConstraint(
                condition=Q(deleted=False),
                fields=('cby', 'year', 'month'),
                name='crm_kam_visit_plan_unique_active_period_per_kam',
            ),
        ),
    ]
