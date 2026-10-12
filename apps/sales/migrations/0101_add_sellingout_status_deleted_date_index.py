from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):

    # CONCURRENTLY builds the index without holding a lock that blocks writes
    # to sales_sellingout (~5.3M rows, live shared dev DB) for the duration -
    # it costs more total time than a plain CREATE INDEX, but doesn't stall
    # other traffic against this table while it builds. Postgres won't allow
    # CONCURRENTLY inside a transaction, hence atomic = False.
    atomic = False

    dependencies = [
        ("sales", "0100_merge_20260907_1126"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="sellingout",
            index=models.Index(
                fields=["status", "deleted", "invoice_date"],
                name="sellingout_status_del_dt_idx",
            ),
        ),
    ]
