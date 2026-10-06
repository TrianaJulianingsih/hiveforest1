from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0044_remove_kamvisitplan_contact'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='kamvisitplan',
            unique_together={('cby', 'year', 'month')},
        ),
    ]