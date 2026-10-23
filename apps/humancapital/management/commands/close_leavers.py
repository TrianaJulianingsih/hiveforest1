from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.humancapital.models import Employee


class Command(BaseCommand):
    help = ("Employees whose last working day (terminated) has passed but are still active: end their seats, "
            "mark them inactive and switch their login off. Safe to run daily (e.g. from cron/Jenkins).")

    def handle(self, *args, **options):
        due = Employee.objects.filter(deleted=False, status=1, terminated__lt=timezone.localdate())
        count = 0
        for employee in due.iterator():
            employee.apply_leaving(employee.terminated)
            count += 1
        self.stdout.write(self.style.SUCCESS(f"Closed {count} leaver(s)."))
