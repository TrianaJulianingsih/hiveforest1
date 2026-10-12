from django.db import migrations

from apps.base.utils.translation_utils import clear_translation_cache

# The Doctor List page (html_dashboard/hcp_list.html) header still read
# "Healthcare Professionals" even though the menu item for this same page was
# already renamed "Doctor List" back in 0032_seed_hcp_translations_and_menu_labels.
# Bring the on-page title in line with that naming.
OLD_TITLE = "Healthcare Professionals"
NEW_TITLE = "Doctors"


def update_page_title(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(
        module__code="hcp_list", key="page_title", default_value=OLD_TITLE
    ).update(default_value=NEW_TITLE)
    clear_translation_cache("hcp_list")


def revert_page_title(apps, schema_editor):
    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(
        module__code="hcp_list", key="page_title", default_value=NEW_TITLE
    ).update(default_value=OLD_TITLE)
    clear_translation_cache("hcp_list")


class Migration(migrations.Migration):

    dependencies = [
        ("crm", "0037_seed_profile_page_translations"),
    ]

    operations = [
        migrations.RunPython(update_page_title, revert_page_title),
    ]
