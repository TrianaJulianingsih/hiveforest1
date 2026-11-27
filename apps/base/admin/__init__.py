from django.contrib import admin
from apps.base.admin_base import BaseModelAdmin

# Core Base Model Admins
from .base_admin import *  # noqa: F401, F403

# Custom Base Admins
from .currency_admin import CurrencyAdmin  # noqa: F401
from .translation_admin import (  # noqa: F401
    TranslationModuleAdmin,
    TranslationKeyAdmin,
    TranslationAdmin,
)
