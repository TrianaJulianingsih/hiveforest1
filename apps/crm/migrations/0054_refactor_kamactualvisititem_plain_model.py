from django.db import migrations


def purge_soft_deleted_actual_visit_items(apps, schema_editor):
    KAMActualVisitItem = apps.get_model('crm', 'KAMActualVisitItem')
    KAMActualVisitItem.objects.filter(deleted=True).delete()


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0053_remove_kamvisitplanitem_title_and_more'),
    ]

    operations = [
        migrations.RunPython(
            purge_soft_deleted_actual_visit_items,
            migrations.RunPython.noop,
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='cat',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='cby',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='dat',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='dby',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='deleted',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='description',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='name',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='slug',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='status',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='uat',
        ),
        migrations.RemoveField(
            model_name='kamactualvisititem',
            name='uby',
        ),
    ]
