from django.db import migrations

KEY = "filter_label_years"
DEFAULT_VALUE = "Years"
ID_VALUE = "Tahun"


def add_translation(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code="hospital_sales_dashboard", defaults={"name": "Hospital - Sales Dashboard"}
    )
    translation_key, _ = TranslationKey.objects.get_or_create(
        module=module, key=KEY, defaults={"name": KEY, "default_value": DEFAULT_VALUE}
    )
    Translation.objects.get_or_create(
        translation_key=translation_key, language="id",
        defaults={"value": ID_VALUE, "name": f"{KEY}_id"},
    )


def remove_translation(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code="hospital_sales_dashboard", key=KEY).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0041_add_hospital_sales_dashboard_table_translation"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
