from django.contrib import admin
from apps.base.models.translation_models import (
    TranslationModule,
    TranslationKey,
    Translation,
)


# ═══════════════════════════════════════════════════════════
# FaisalS | Translation Admin - Custom Translation System
# ═══════════════════════════════════════════════════════════
class TranslationInline(admin.StackedInline):
    model = Translation
    extra = 0
    fields = ["language", "value", "status"]
    verbose_name = "Translation"
    verbose_name_plural = "Translations by Language"

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        """Customize form fields for better display"""
        if db_field.name == "value":
            kwargs["widget"] = admin.widgets.AdminTextareaWidget(
                attrs={
                    "rows": 3,
                    "cols": 80,
                    "style": "width: 100%; font-family: monospace;",
                }
            )
        return super().formfield_for_dbfield(db_field, request, **kwargs)


@admin.register(TranslationModule)
class TranslationModuleAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "description", "status", "cat", "cby"]
    list_filter = ["status"]
    search_fields = ["code", "name", "description"]
    ordering = ["code"]

    fieldsets = (
        ("Module Information", {"fields": ("code", "name", "description", "status")}),
        (
            "Metadata",
            {"fields": ("cat", "cby", "uat", "uby"), "classes": ("collapse",)},
        ),
    )


@admin.register(TranslationKey)
class TranslationKeyAdmin(admin.ModelAdmin):
    list_display = ["module", "key", "name", "default_value_preview", "status"]
    list_filter = ["module", "status"]
    search_fields = ["key", "name", "default_value"]
    ordering = ["module", "key"]
    inlines = [TranslationInline]

    fieldsets = (
        ("Key Information", {"fields": ("module", "key", "name")}),
        (
            "Default Value",
            {
                "fields": ("default_value",),
                "description": "This is the fallback value when no translation is available.",
            },
        ),
        ("Settings", {"fields": ("status", "description"), "classes": ("collapse",)}),
    )

    def default_value_preview(self, obj):
        """Show preview of default value"""
        if not obj.default_value:
            return "-"
        return (
            obj.default_value[:50] + "..."
            if len(obj.default_value) > 50
            else obj.default_value
        )

    default_value_preview.short_description = "Default Value"


@admin.register(Translation)
class TranslationAdmin(admin.ModelAdmin):
    list_display = ["translation_key", "language", "value_preview", "status"]
    list_filter = ["language", "translation_key__module", "status"]
    search_fields = ["translation_key__key", "value"]
    ordering = ["translation_key", "language"]

    def value_preview(self, obj):
        return obj.value[:100] + "..." if len(obj.value) > 100 else obj.value

    value_preview.short_description = "Value"
