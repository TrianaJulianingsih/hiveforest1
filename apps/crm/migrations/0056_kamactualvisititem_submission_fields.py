from django.conf import settings
from django.db import migrations, models


def migrate_existing_item_submission_state(apps, schema_editor):
    KAMActualVisit = apps.get_model('crm', 'KAMActualVisit')
    KAMActualVisitItem = apps.get_model('crm', 'KAMActualVisitItem')

    submitted_actuals = KAMActualVisit.objects.filter(actual_status=1)
    for actual in submitted_actuals.iterator():
        KAMActualVisitItem.objects.filter(actual_visit=actual).update(
            item_status=1,
            submitted_by_id=actual.submitted_by_id,
            submitted_at=actual.submitted_at,
        )


def reverse_existing_item_submission_state(apps, schema_editor):
    KAMActualVisitItem = apps.get_model('crm', 'KAMActualVisitItem')
    KAMActualVisitItem.objects.update(
        item_status=0,
        submitted_by_id=None,
        submitted_at=None,
    )


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('crm', '0055_add_kamactualvisititem_detail_fields'),
    ]

    operations = [
        migrations.AddField(
            model_name='kamactualvisititem',
            name='item_status',
            field=models.IntegerField(choices=[(0, 'Draft'), (1, 'Submitted')], default=0, verbose_name='Item Status'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='submitted_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='Submitted at'),
        ),
        migrations.AddField(
            model_name='kamactualvisititem',
            name='submitted_by',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=models.deletion.SET_NULL, related_name='kam_actual_visit_items_submitted', to=settings.AUTH_USER_MODEL, verbose_name='Submitted by'),
        ),
        migrations.RunPython(migrate_existing_item_submission_state, reverse_existing_item_submission_state),
    ]
