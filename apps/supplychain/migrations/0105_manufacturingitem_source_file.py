from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('supplychain', '0104_merge_qad_rename_tables'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql="ALTER TABLE public.supplychain_manufacturingitem ADD COLUMN IF NOT EXISTS source_file varchar(255);",
                    reverse_sql="ALTER TABLE public.supplychain_manufacturingitem DROP COLUMN IF EXISTS source_file;",
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name='manufacturingitem',
                    name='source_file',
                    field=models.CharField(blank=True, max_length=255, null=True, verbose_name='Source File'),
                ),
            ],
        ),
    ]
