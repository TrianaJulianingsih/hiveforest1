# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Console i18n Utilities                              ║
# ║  Type: Utility Module                                      ║
# ║  Purpose: Handle translation lookup, js_strings, and       ║
# ║           seeding for console access modules               ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/base/utils/console_i18n_utils.py               ║
# ╚════════════════════════════════════════════════════════════╝

import hashlib
import json
import re

from django.utils.functional import lazy
from django.utils.translation import get_language, gettext

from apps.base.utils.translation_utils import get_module_translations

MODULE_CODE = "console_access"
MODULE_NAME = "Console Access"


def key_for(text):
    """Stable TranslationKey.key for an English phrase (max 100 chars)."""
    slug = re.sub(r"[^A-Za-z0-9]+", "_", text).strip("_") or "blank"  # case kept: "New Group" != "New group"
    if len(slug) > 90:
        slug = slug[:80].rstrip("_") + "_" + hashlib.md5(text.encode("utf-8")).hexdigest()[:8]
    return slug


def _language():
    return (get_language() or "en").split("-")[0]


def ct(text):
    """Translate an English console phrase for the active language."""
    text = str(text)
    lang = _language()
    if lang == "en":
        return text
    value = get_module_translations(MODULE_CODE, lang).get(key_for(text))  # None when the phrase isn't seeded
    return value if value is not None else gettext(text)


ct_lazy = lazy(ct, str)


def js_strings():
    """English -> translated map for the active language, for hfT() in console scripts."""
    lang = _language()
    if lang == "en":
        return "{}"
    from apps.base.models.translation_models import TranslationKey  # avoid import cycle at module load

    translated = get_module_translations(MODULE_CODE, lang)
    defaults = dict(TranslationKey.objects.filter(module__code=MODULE_CODE).values_list("key", "default_value"))
    return json.dumps({defaults[k]: v for k, v in translated.items() if k in defaults and v and v != defaults[k]},
                      ensure_ascii=False)


def seed_phrases(apps, entries):
    """Data-migration helper: add (English, Indonesian) pairs to the Console Access module; existing values are kept."""
    from apps.base.utils.translation_utils import clear_translation_cache

    TranslationModule = apps.get_model("base", "TranslationModule")
    TranslationKey = apps.get_model("base", "TranslationKey")
    Translation = apps.get_model("base", "Translation")
    module, _ = TranslationModule.objects.get_or_create(code=MODULE_CODE, defaults={"name": MODULE_NAME})
    for english, indonesian in entries:
        key = key_for(english)
        tkey, _ = TranslationKey.objects.get_or_create(
            module=module, key=key, defaults={"name": english[:100], "default_value": english}
        )
        Translation.objects.get_or_create(
            translation_key=tkey, language="id", defaults={"value": indonesian, "name": f"{key}_id"[:100]}
        )
    clear_translation_cache(MODULE_CODE)


def unseed_phrases(apps, entries):
    from apps.base.utils.translation_utils import clear_translation_cache

    TranslationKey = apps.get_model("base", "TranslationKey")
    TranslationKey.objects.filter(module__code=MODULE_CODE, key__in=[key_for(e) for e, _ in entries]).delete()
    clear_translation_cache(MODULE_CODE)
