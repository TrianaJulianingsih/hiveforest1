from modeltranslation.translator import register, TranslationOptions
from apps.base.models.version_models import AppVersion, VersionFeature


@register(AppVersion)
class AppVersionTranslationOptions(TranslationOptions):
    fields = ("title", "description")


@register(VersionFeature)
class VersionFeatureTranslationOptions(TranslationOptions):
    fields = ("title", "description")
