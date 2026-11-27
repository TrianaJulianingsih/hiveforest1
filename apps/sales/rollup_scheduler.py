import logging
import os
import threading
import time

logger = logging.getLogger(__name__)

DEFAULT_INTERVAL_SECONDS = 2 * 60 * 60  # 2 hours

_started = False
_lock = threading.Lock()


def start_rollup_scheduler():
    # Runs refresh_sales_rollup (see apps/sales/management/commands) on a
    # timer, in a background daemon thread inside the same process - there is
    # no cron/Celery in this project, and production's own deployment infra
    # (docker-compose) lives in a separate repo this codebase can't reach, so
    # this is the one place scheduling can actually be wired up from here.
    #
    # Caveat: this counts processes, not machines - if the web service is
    # ever scaled to multiple gunicorn workers (currently it isn't; the
    # Dockerfile's CMD has no --workers flag, so gunicorn defaults to one),
    # each worker starts its own copy of this thread, and the refresh would
    # run once per worker per interval instead of once total. Harmless
    # (delete-then-rebuild is idempotent) but wasteful - worth revisiting if
    # that ever changes, e.g. by moving this to a dedicated scheduled job.
    global _started
    with _lock:
        if _started:
            return
        _started = True

    interval_seconds = int(os.environ.get("SALES_ROLLUP_INTERVAL_SECONDS", DEFAULT_INTERVAL_SECONDS))
    thread = threading.Thread(
        target=_loop, args=(interval_seconds,), name="sales-rollup-scheduler", daemon=True,
    )
    thread.start()
    logger.info("Sales rollup scheduler started (refreshing every %ss)", interval_seconds)


def _loop(interval_seconds):
    from django.core.management import call_command

    while True:
        try:
            call_command("refresh_sales_rollup")
        except Exception:
            logger.exception("refresh_sales_rollup failed")
        time.sleep(interval_seconds)
