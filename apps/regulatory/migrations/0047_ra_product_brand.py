from django.db import migrations

OLD = "productname"
NEW = "productbrand"


def rename_permissions(apps, schema_editor, old=OLD, new=NEW):
    # Django keeps the old codenames on a model rename; without this the RA group loses Product Brand access
    Permission = apps.get_model("auth", "Permission")
    for action in ("add", "change", "delete", "view"):
        Permission.objects.filter(content_type__app_label="regulatory", codename=f"{action}_{old}").update(
            codename=f"{action}_{new}",
            name=f"Can {action} Product Brand",
        )


def restore_permissions(apps, schema_editor):
    rename_permissions(apps, schema_editor, old=NEW, new=OLD)


class Migration(migrations.Migration):

    dependencies = [
        ("regulatory", "0046_ra_lookup_code_optional"),
    ]

    operations = [
        # Table name fixed first, so the rename below changes nothing in the database
        migrations.AlterModelTable(name="productname", table="regulatory_productname"),
        migrations.RenameModel(old_name="ProductName", new_name="ProductBrand"),
        migrations.RunPython(rename_permissions, restore_permissions),
    ]