from django.db import migrations

KEYS = {
    "label_entries": ("entries", None, "entri"),
    "search_placeholder": ("Search products in this table", None, "Cari produk di tabel ini"),
}


def add_translations(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module, _ = TranslationModule.objects.get_or_create(
        code="hospital_sales_dashboard", defaults={"name": "Hospital - Sales Dashboard"}
    )
    for key, (default_value, en_value, id_value) in KEYS.items():
        translation_key, _ = TranslationKey.objects.get_or_create(
            module=module, key=key, defaults={"name": key, "default_value": default_value},
        )
        if en_value is not None:
            Translation.objects.get_or_create(
                translation_key=translation_key, language="en",
                defaults={"value": en_value, "name": f"{key}_en"},
            )
        Translation.objects.get_or_create(
            translation_key=translation_key, language="id",
            defaults={"value": id_value, "name": f"{key}_id"},
        )


def remove_translations(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code="hospital_sales_dashboard", key__in=KEYS.keys()).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0042_add_hospital_sales_dashboard_filter_translation"),
    ]

    operations = [
        migrations.RunPython(add_translations, remove_translations),
    ]
