from django.db import migrations

KEY = "btn_sales_tab"
DEFAULT_VALUE = "Sales Tab"
ID_VALUE = "Tab Penjualan"


def add_translation(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code="hospital_profile", defaults={"name": "Hospital - Profile"}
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
    TranslationKey.objects.filter(module__code="hospital_profile", key=KEY).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0039_seed_hospital_sales_dashboard_translations"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
