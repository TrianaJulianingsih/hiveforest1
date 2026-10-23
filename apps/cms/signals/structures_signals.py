# ╔════════════════════════════════════════════════════════════╗
# ║  Name: structures_signals                                  ║
# ║  Type: Signal                                              ║
# ║  Purpose: Handle CMS structures signals & cache eviction   ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/cms/signals/structures_signals.py              ║
# ║  Created: 2025 by HiveForest Team                          ║
# ║  Updates: 2026-10-14 - Add sidebar access cache eviction   ║
# ╚════════════════════════════════════════════════════════════╝
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem
from apps.base.context_processors import clear_has_access_cache


@receiver(post_save, sender=ApplicationList)
def update_modulelist_code_on_application_save(sender, instance, created, **kwargs):
    if not created:  # Only update if the ApplicationList is not newly created
        for module_list in ModuleList.objects.filter(application=instance):
            module_list.code = f"{instance.code}-{module_list.initial}"
            module_list.save()


@receiver(post_delete, sender=ApplicationList)
def delete_related_modulelist_on_application_delete(sender, instance, **kwargs):
    ModuleList.objects.filter(application=instance).delete()


@receiver(post_save, sender=ModuleList)
def update_modulelist_code_on_module_save(sender, instance, created, **kwargs):
    if created:
        ModuleList.objects.filter(pk=instance.pk).update(
            code=f"{instance.application.code}-{instance.initial}"
        )


@receiver(post_save, sender=ApplicationList)
@receiver(post_delete, sender=ApplicationList)
@receiver(post_save, sender=ModuleList)
@receiver(post_delete, sender=ModuleList)
@receiver(post_save, sender=MenuItem)
@receiver(post_delete, sender=MenuItem)
def invalidate_sidebar_access_cache(sender, **kwargs):
    """Automatically clear sidebar access cache when any menu structure changes,
    ensuring admin/user changes are reflected immediately across all sessions."""
    clear_has_access_cache()