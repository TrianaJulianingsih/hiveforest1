from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0048_alter_kamvisitplanitem_unique_together'),
    ]

    operations = [
        migrations.AddField(
            model_name='kamvisitplanitem',
            name='visit_type',
            field=models.IntegerField(choices=[(0, 'Planned Visit'), (1, 'Unplanned Visit')], default=0, verbose_name='Visit Type'),
        ),
    ]