from django.db import migrations

KEY = "label_in_total"
DEFAULT_VALUE = "in total"
ID_VALUE = "total"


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
        ("crm", "0040_add_hospital_profile_sales_tab_translation"),
    ]

    operations = [
        migrations.RunPython(add_translation, remove_translation),
    ]
