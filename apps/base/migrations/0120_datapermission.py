import django.db.models.deletion
from django.db import migrations, models

# Access Data now covers products too: BusinessPermission becomes DataPermission (rename keeps saved scopes).
STATE_CHOICES = [('allow', 'Allow Specific'), ('allow_all', 'Allow All'), ('deny', 'Deny Specific'), ('deny_all', 'Deny All'), ('not_set', 'Not Set')]


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0119_seed_console_access_data_translations'),
        ('sales', '0110_merge_20261005_1023'),
    ]

    operations = [
        migrations.RenameModel(old_name='BusinessPermission', new_name='DataPermission'),
        migrations.AlterModelOptions(
            name='datapermission',
            options={'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')], 'verbose_name': 'Data Permission', 'verbose_name_plural': 'Data Permissions'},
        ),
        migrations.AlterField(
            model_name='datapermission',
            name='role',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='data_permissions', to='base.role', verbose_name='Role'),
        ),
        migrations.AddField(
            model_name='datapermission',
            name='product_state',
            field=models.CharField(choices=STATE_CHOICES, default='not_set', max_length=10, verbose_name='Product State'),
        ),
        migrations.AddField(
            model_name='datapermission',
            name='product_group',
            field=models.ManyToManyField(blank=True, to='sales.productgroup', verbose_name='Product Group'),
        ),
        migrations.AddField(
            model_name='datapermission',
            name='product_subgroup',
            field=models.ManyToManyField(blank=True, to='sales.productsubgroup', verbose_name='Product Subgroup'),
        ),
        migrations.AddField(
            model_name='datapermission',
            name='product',
            field=models.ManyToManyField(blank=True, to='sales.product', verbose_name='Product'),
        ),
    ]
