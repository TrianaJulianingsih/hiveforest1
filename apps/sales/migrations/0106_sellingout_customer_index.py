from django.contrib.postgres.operations import AddIndexConcurrently
from django.db import migrations, models


class Migration(migrations.Migration):
    atomic = False

    dependencies = [
        ("sales", "0105_sellingout_customer"),
    ]

    operations = [
        AddIndexConcurrently(
            model_name="sellingout",
            index=models.Index(fields=["customer"], name="sellingout_customer_id_idx"),
        ),
    ]
