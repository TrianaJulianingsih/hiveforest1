from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0054_refactor_kamactualvisititem_plain_model'),
    ]

    operations = [
        migrations.AddField(
            model_name='kamactualvisititem',
            name='activity',
            field=models.TextField(blank=True, default='', verbose_name='Activity'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='address',
            field=models.TextField(blank=True, default='', verbose_name='Address'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='feedback',
            field=models.TextField(blank=True, default='', verbose_name='Feedback'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='follow_up',
            field=models.TextField(blank=True, default='', verbose_name='Follow Up'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='kompetitor',
            field=models.CharField(blank=True, max_length=255, null=True, verbose_name='Kompetitor'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='latitude',
            field=models.DecimalField(blank=True, decimal_places=14, max_digits=19, null=True, verbose_name='Latitude'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='longitude',
            field=models.DecimalField(blank=True, decimal_places=14, max_digits=19, null=True, verbose_name='Longitude'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='product',
            field=models.CharField(blank=True, max_length=255, null=True, verbose_name='Product'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='tender_value',
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=15, null=True, verbose_name='Tender Value'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='visit_time',
            field=models.TimeField(blank=True, null=True, verbose_name='Visit Time'),
        ),
    ]
