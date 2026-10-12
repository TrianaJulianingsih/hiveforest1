from django.apps import AppConfig


class BomConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    # name = 'bom'
    name = 'apps.bom'
    verbose_name = "Business Operation Management"
