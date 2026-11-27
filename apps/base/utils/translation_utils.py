from django.core.cache import cache
from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation


# ═══════════════════════════════════════════════════════════
# FaisalS | Translation Admin - Custom Translation System
# ═══════════════════════════════════════════════════════════
class SafeTranslationDict(dict):
    def __getattr__(self, key):
        return self.get(key, key)

    def __getitem__(self, key):
        return self.get(key, key)


MISSING_KEY = "__missing__"  # cached marker so an unseeded key doesn't hit the DB on every render


def get_translation(module_code, key, language="en", default=None):
    cache_key = f"trans_{module_code}_{key}_{language}"

    cached_value = cache.get(cache_key)
    if cached_value == MISSING_KEY:
        return default or key
    if cached_value is not None:
        return cached_value

    try:
        translation_key = TranslationKey.objects.select_related("module").get(
            module__code=module_code, key=key
        )

        translation = Translation.objects.filter(
            translation_key=translation_key, language=language
        ).first()

        if translation:
            value = translation.value
        else:
            value = translation_key.default_value or default or key

        cache.set(cache_key, value, 3600)
        return value

    except (TranslationModule.DoesNotExist, TranslationKey.DoesNotExist):
        cache.set(cache_key, MISSING_KEY, 3600)
        return default or key


def get_module_translations(module_code, language="en"):
    cache_key = f"trans_module_{module_code}_{language}"

    cached_value = cache.get(cache_key)
    if cached_value is not None:
        return SafeTranslationDict(cached_value)

    try:
        module = TranslationModule.objects.get(code=module_code)

        # One query for every value instead of one per key (unique per key + language)
        values = dict(
            Translation.objects.filter(translation_key__module=module, language=language)
            .values_list("translation_key_id", "value")
        )
        result = {}
        for trans_key in module.translation_keys.all():
            if trans_key.pk in values:
                result[trans_key.key] = values[trans_key.pk]
            else:
                result[trans_key.key] = trans_key.default_value or trans_key.key

        cache.set(cache_key, result, 3600)
        return SafeTranslationDict(result)

    except TranslationModule.DoesNotExist:
        return SafeTranslationDict()


def clear_translation_cache(module_code=None):
    if module_code:
        for lang in ["en", "id", "en-us", "id-id"]:
            cache.delete(f"trans_module_{module_code}_{lang}")
    else:
        if hasattr(cache, "delete_pattern"):
            try:
                cache.delete_pattern("trans_*")
            except Exception:
                cache.clear()
        else:
            cache.clear()
