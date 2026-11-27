import os
import sys

from django.apps import AppConfig


class SalesConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.sales'
    verbose_name = "Sales Application"

    def ready(self):
        # Opt-in (RUN_SALES_ROLLUP_SCHEDULER=1) and only under the actual web
        # server process, never a one-off `manage.py` invocation (migrate,
        # collectstatic, shell, this very refresh_sales_rollup command run by
        # hand, tests, ...) - ready() fires for every one of those too, and
        # none of them should spin up a background scheduler thread.
        if os.environ.get("RUN_SALES_ROLLUP_SCHEDULER") != "1":
            return
        if any("manage.py" in arg for arg in sys.argv):
            return
        from apps.sales.rollup_scheduler import start_rollup_scheduler
        start_rollup_scheduler()