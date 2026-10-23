from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db.models.deletion import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatoryChoicesMixin                              ║
# ║  Type: ModelAdmin mixin                                    ║
# ║  Purpose: Hide soft deleted rows from form dropdowns       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\admin_mixins.py               ║
# ║  Created: Sep/22-2026 by Akram                             ║
# ║  Updates: Oct/01-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatoryChoicesMixin:
    # FK fields whose label starts with the code (names repeat across codes)
    code_label_fields = ()

    @property
    def media(self):
        from django import forms
        from django.conf import settings

        extra = "" if settings.DEBUG else ".min"
        # jQuery listed first so select2 binds to django.jQuery, like admin core
        return super().media + forms.Media(
            js=(
                f"admin/js/vendor/jquery/jquery{extra}.js",
                f"admin/js/vendor/select2/select2.full{extra}.js",
                "admin/js/jquery.init.js",
                "custom/js/ra_searchable_select.js",
            ),
            css={
                "screen": (
                    f"admin/css/vendor/select2/select2{extra}.css",
                    "admin/css/autocomplete.css",
                    "custom/css/ra_select.css",
                ),
            },
        )

    @staticmethod
    def choice_label(obj, use_code):
        label = f"{obj.code} - {obj.name}" if use_code else str(obj)
        if getattr(obj, "status", 1) == 0:
            label += " (Inactive)"
        return label

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        model = db_field.related_model
        if "queryset" not in kwargs and hasattr(model, "deleted"):
            kwargs["queryset"] = model._default_manager.filter(deleted=False)
        formfield = super().formfield_for_foreignkey(db_field, request, **kwargs)
        if formfield is not None:
            use_code = db_field.name in self.code_label_fields
            formfield.label_from_instance = lambda obj: self.choice_label(obj, use_code)
            css_class = formfield.widget.attrs.get("class", "")
            formfield.widget.attrs["class"] = f"{css_class} ra-searchable".strip()
        return formfield


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: RegulatorySoftDeleteAdminMixin                      ║
# ║  Type: ModelAdmin mixin                                    ║
# ║  Purpose: Delete actions follow on_delete and permissions  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\regulatory\admin\admin_mixins.py               ║
# ║  Created: Oct/01-2026 by Akram                             ║
# ║  Updates: Oct/04-2026 by Akram                             ║
# ╚════════════════════════════════════════════════════════════╝
class RegulatorySoftDeleteAdminMixin:
    # Must come before MassActionMixin. The base delete page and mass action flag
    # rows directly, so on_delete rules and permissions are applied here instead.
    # Django 6 removed ModelAdmin.log_deletion(); the base admin and this mixin still call it
    def log_deletion(self, request, obj, object_repr):
        return self.log_deletions(request, [obj])

    def get_actions(self, request):
        actions = super().get_actions(request)
        if not request.user.is_superuser:
            actions.pop("delete_selected", None)
        if not self.has_delete_permission(request):
            actions.pop("delete_items", None)
            actions.pop("restore_items", None)
        if not self.has_change_permission(request):
            actions.pop("activate_items", None)
            actions.pop("deactivate_items", None)
        return actions

    def delete_items(self, request, queryset):
        if not self.has_delete_permission(request):
            raise PermissionDenied
        deleted = 0
        for obj in queryset.filter(deleted=False):
            try:
                obj.delete()
            except ProtectedError as error:
                self.message_user(request, error.args[0], messages.ERROR)
                continue
            self.log_deletion(request, obj, f"{obj}")
            deleted += 1
        if deleted:
            self.message_user(request, f"Successfully deleted {deleted} {self.model._meta.verbose_name_plural}.", messages.SUCCESS)

    def delete_view(self, request, object_id, extra_context=None):
        obj = self.get_object(request, object_id) if request.method == "POST" else None
        if obj is None:
            return super().delete_view(request, object_id, extra_context)
        if not self.has_delete_permission(request, obj):
            raise PermissionDenied
        opts = self.model._meta
        try:
            obj.delete()
        except ProtectedError as error:
            self.message_user(request, error.args[0], messages.ERROR)
            return redirect(reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[obj.pk]))
        self.log_deletion(request, obj, f"{obj}")
        self.message_user(request, f"{opts.verbose_name} '{obj}' has been deleted.", messages.SUCCESS)
        return redirect(reverse(f"admin:{opts.app_label}_{opts.model_name}_changelist"))