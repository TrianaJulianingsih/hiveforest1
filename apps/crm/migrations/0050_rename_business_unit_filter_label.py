from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# col_business_unit used to label the product table's own Business Unit
# column (removed - see 0049's revision) and is now reused only for the
# table's Business Unit filter dropdown. The seeded value was literally
# ALL CAPS text ("BUSINESS UNIT"), not a CSS transform, so the filter label
# rendered shouting even though nothing else on that row does - shorten it
# to plain "Business" to match.
MODULE_CODE = "hospital_sales_dashboard"
KEY = "col_business_unit"

NEW_DEFAULT = "Business"
NEW_ID = "Bisnis"

OLD_DEFAULT = "BUSINESS UNIT"
OLD_ID = "UNIT BISNIS"


def apply_changes(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module = TranslationModule.objects.filter(code=MODULE_CODE).first()
    if not module:
        return
    TranslationKey.objects.filter(module=module, key=KEY).update(default_value=NEW_DEFAULT)
    Translation.objects.filter(translation_key__module=module, translation_key__key=KEY, language="en").update(
        value=NEW_DEFAULT
    )
    Translation.objects.filter(translation_key__module=module, translation_key__key=KEY, language="id").update(
        value=NEW_ID
    )
    clear_translation_cache(MODULE_CODE)


def revert_changes(apps, schema_editor):
    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")

    module = TranslationModule.objects.filter(code=MODULE_CODE).first()
    if not module:
        return
    TranslationKey.objects.filter(module=module, key=KEY).update(default_value=OLD_DEFAULT)
    Translation.objects.filter(translation_key__module=module, translation_key__key=KEY, language="en").update(
        value=OLD_DEFAULT
    )
    Translation.objects.filter(translation_key__module=module, translation_key__key=KEY, language="id").update(
        value=OLD_ID
    )
    clear_translation_cache(MODULE_CODE)


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0049_hospital_sales_table_revision_translations"),
    ]

    operations = [
        migrations.RunPython(apply_changes, revert_changes),
    ]
