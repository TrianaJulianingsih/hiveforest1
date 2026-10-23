from django.db import models
from django.conf import settings
from django.utils import timezone
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from django_currentuser.middleware import get_current_user, get_current_authenticated_user
from .manager_models import NonDeletedManager
from apps.base.choices import STATUS_CHOICES, Status

class GenericAbstract(models.Model):
    name = models.CharField(max_length=100, null=False, blank=True, default="", verbose_name="Name")
    description = models.CharField(max_length=255, null=True, blank=True, default="", verbose_name="Description")
    remark = models.CharField(max_length=255, null=True, blank=True, verbose_name="Remark")
    status = models.IntegerField(choices=STATUS_CHOICES, default=Status.ACTIVE.value, verbose_name="Status")
    slug = models.SlugField(max_length=255, default=None, unique=True, blank=True, null=True, verbose_name="Slug")
    cat = models.DateTimeField(
        auto_now_add=True,
        verbose_name= "Created at"
    )
    cby = models.ForeignKey(
        'auth.user',
        related_name='+',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        verbose_name="Created by"
    )
    uat = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Updated at"
    )
    uby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="%(class)s_updated",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Updated by"
    )
    dat = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Deleted at"
    )
    dby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="%(class)s_deleted",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Deleted by"
    )
    deleted = models.BooleanField(default=False) # Soft Delete flag
    

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not hasattr(self, '_original_values'):
            self._original_values = self._get_abstract_instance_dict()

    def _get_abstract_instance_dict(self):
        if not self.pk:
            return {}
        data = {}
        for field in self._meta.concrete_fields:
            if field.attname in self.__dict__:
                data[field.name] = self.__dict__[field.attname]
        return data

    def __str__(self):
        return f"{self.name}"

    def save(self, *args, **kwargs):
        from apps.base.mixins import SystemLogModelMixin
        has_mixin = isinstance(self, SystemLogModelMixin)

        is_new = not self.pk
        old_data = {}
        if not is_new and not has_mixin:
            if hasattr(self, '_original_values') and self._original_values:
                old_data = self._original_values
            else:
                try:
                    original = self.__class__.objects.get(pk=self.pk)
                    old_data = original._get_abstract_instance_dict()
                except Exception:
                    old_data = {}

        # Slug generation and update on name change
        if self.name:
            regenerate_slug = False
            if not self.slug or not self.pk:
                regenerate_slug = True
            else:
                orig = self.__class__.objects.filter(pk=self.pk).values('name', 'slug').first()
                if orig and (orig['name'] != self.name or not self.slug):
                    regenerate_slug = True

            if regenerate_slug:
                base_slug = slugify(self.name) or "item"
                slug = base_slug
                counter = 1
                while self.__class__.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                    slug = f"{base_slug}-{counter}"
                    counter += 1
                self.slug = slug

        # Code auto-generation on create
        if hasattr(self, 'code') and not self.code:
            if hasattr(self, '_generate_code') and callable(getattr(self, '_generate_code')):
                self.code = self._generate_code()
            elif hasattr(self, 'generate_code') and callable(getattr(self, 'generate_code')):
                self.code = self.generate_code()

        # Handle cby & uby
        user = kwargs.pop('user', get_current_authenticated_user())
        if not self.pk:  # On create
            if user:
                self.cby = user  # Set 'created by'
            self.uat = None  # 'Updated at' should not be set on creation
            self.uby = None  # 'Updated by' should not be set on creation
        else:  # On update
            if user:
                self.uby = user  # Set 'updated by'
            self.uat = timezone.now()  # Always update the 'updated at' timestamp

        if self.status == 'Active':
            self.status = 1
        elif self.status == 'Inactive':
            self.status = 0

        super().save(*args, **kwargs)

        if not has_mixin:
            new_data = self._get_abstract_instance_dict()
            from apps.base.services.system_log_service import SystemLogService, get_changes
            from apps.base.models.system_log_models import LogAction

            module_name = self._meta.app_label.title()
            feature_name = self._meta.verbose_name.title()

            if is_new:
                SystemLogService.log(
                    action=LogAction.CREATE,
                    module=module_name,
                    feature=feature_name,
                    obj=self,
                    description=f"Created {self._meta.verbose_name} record.",
                    new_data=new_data,
                    status="SUCCESS",
                    log_type="DATA_CHANGE",
                    metadata={"log_group": "DATA_CHANGE"},
                )
            else:
                changes = get_changes(old_data, new_data)
                if changes:
                    SystemLogService.log(
                        action=LogAction.UPDATE,
                        module=module_name,
                        feature=feature_name,
                        obj=self,
                        description=f"Updated {self._meta.verbose_name} record.",
                        old_data=old_data,
                        new_data=new_data,
                        metadata={"changes": changes, "log_group": "DATA_CHANGE"},
                        status="SUCCESS",
                        log_type="DATA_CHANGE",
                    )
            self._original_values = self._get_abstract_instance_dict()
    
    def delete(self, *args, **kwargs):
        from apps.base.mixins import SystemLogModelMixin
        has_mixin = isinstance(self, SystemLogModelMixin)
        old_data = self._get_abstract_instance_dict() if not has_mixin else {}

        user = get_current_user()
        self.deleted = True
        self.dat = timezone.now()
        self.dby = user
        self.save()

        if not has_mixin:
            from apps.base.services.system_log_service import SystemLogService
            from apps.base.models.system_log_models import LogAction

            module_name = self._meta.app_label.title()
            feature_name = self._meta.verbose_name.title()

            SystemLogService.log(
                action=LogAction.DELETE,
                module=module_name,
                feature=feature_name,
                obj=self,
                description=f"Soft deleted {self._meta.verbose_name} record.",
                old_data=old_data,
                status="SUCCESS",
                log_type="DATA_CHANGE",
                metadata={"log_group": "DATA_CHANGE", "action_type": "soft_delete"},
            )


    def is_deleted(self):
        return self.deleted

    objects = models.Manager()
    nondeleted_objects = NonDeletedManager()

    class Meta:
        abstract = True
