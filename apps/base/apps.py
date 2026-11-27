from django.apps import AppConfig


class BaseConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.base"
    verbose_name = "Base Application"

    def ready(self):
        from django.contrib.auth.models import Permission
        from django.contrib.contenttypes.models import ContentType
        import apps.base.authentication_signals  # noqa: F401
        import apps.base.signals  # noqa: F401
        import apps.base.system_log_signals  # noqa: F401
        # Patch bleach.clean to support styles parameter from django_summernote
        import bleach
        from django_summernote.settings import ALLOWED_TAGS, ATTRIBUTES
        _original_clean = getattr(bleach, "_orig_clean", bleach.clean)
        bleach._orig_clean = _original_clean

        def _safe_bleach_clean(text, tags=None, attributes=None, styles=None, **kwargs):
            if text is None:
                return text
            kwargs.pop("styles", None)
            if tags is None:
                tags = ALLOWED_TAGS
            if attributes is None:
                attributes = ATTRIBUTES
            return _original_clean(text, tags=tags, attributes=attributes, **kwargs)

        bleach.clean = _safe_bleach_clean

        Permission._meta.verbose_name = "Permission"
        Permission._meta.verbose_name_plural = "Permissions"
        ContentType._meta.verbose_name = "Content Type"
        ContentType._meta.verbose_name_plural = "Content Types"

        # Dynamically create schemas on test database connection
        from django.db.backends.signals import connection_created
        def create_test_schemas(sender, connection, **kwargs):
            if connection.vendor == 'postgresql':
                with connection.cursor() as cursor:
                    cursor.execute("CREATE SCHEMA IF NOT EXISTS analytics;")
        connection_created.connect(create_test_schemas)

        # Role > Data Access: limit business/product data to the user's role scopes, app-wide
        from apps.base.utils.data_scope_filter_utils import install as install_data_scope
        install_data_scope()

