"""Console Access (Users / Roles / Groups / Access) strings, translated through the DB Translation Admin.

Phrases are stored in the "console_access" TranslationModule, keyed by key_for(english). Anything not seeded
there falls back to Django's gettext, so stock words ("User" -> "Pengguna") keep working.
"""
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
    from apps.base.models import TranslationKey  # avoid import cycle at module load

    translated = get_module_translations(MODULE_CODE, lang)
    defaults = dict(TranslationKey.objects.filter(module__code=MODULE_CODE).values_list("key", "default_value"))
    return json.dumps({defaults[k]: v for k, v in translated.items() if k in defaults and v and v != defaults[k]},
                      ensure_ascii=False)
