
import os
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "cfg.settings")

import django
django.setup()

from django.db import connection, transaction
from django.utils import timezone

from apps.humancapital.models.employee_models import Employee, EmployeeLevel
from apps.humancapital.models.learning_models import (
    HumancapitalLearningCategory,
    HumancapitalLearningProgram,
    HumancapitalLearningTopic,
    HumancapitalLearningSchedule,
)


def run():
    db_name = connection.settings_dict["NAME"]

    if db_name != "hiveforest_dev":
        raise RuntimeError(f"Database tidak aman untuk seed: {db_name}")

    print("Database:", db_name)

    # Employee.create_user_account() dipanggil oleh Employee.save().
    # Patch ini menjaga pembuatan User tetap berjalan, tetapi tanpa email.
    original_create_user_account = Employee.create_user_account

    def create_user_without_email(self, email=None, password=None, send_email=True):
        return original_create_user_account(
            self,
            email=email,
            password=password,
            send_email=False,
        )

    with patch.object(
        Employee,
        "create_user_account",
        create_user_without_email,
    ):
        with transaction.atomic():

            # 1. Employee Levels
            levels = {}

            for name, code, rank in [
                ("Staff", "STF", 1),
                ("Supervisor", "SPV", 2),
                ("Manager", "MGR", 3),
            ]:
                level, created = EmployeeLevel.objects.get_or_create(
                    code=code,
                    defaults={
                        "name": name,
                        "sort_rank": rank,
                    },
                )
                levels[name] = level

            # 2. Employees
            employees = {}

            for name, email, code, level_name in [
                ("Andi Test", "andi.learning@example.com", "LT001", "Staff"),
                ("Budi Test", "budi.learning@example.com", "LT002", "Supervisor"),
                ("Citra Test", "citra.learning@example.com", "LT003", "Manager"),
            ]:
                employee = Employee.objects.filter(email=email).first()

                if employee is None:
                    employee = Employee(
                        name=name,
                        email=email,
                        code=code,
                        employee_level=levels[level_name],
                    )
                    employee.save()
                    print("Employee dibuat:", name)
                else:
                    print("Employee sudah ada:", name)

                employees[level_name] = employee

            # 3. Learning Category
            category, _ = HumancapitalLearningCategory.objects.get_or_create(
                code="LT-CAT-001",
                defaults={"name": "Learning Development"},
            )

            # 4. Learning Program
            program, _ = HumancapitalLearningProgram.objects.get_or_create(
                code="LT-PRG-001",
                defaults={
                    "name": "Public Training Program",
                    "category": category,
                    "passing_score": Decimal("80.00"),
                },
            )

            # 5. Topics and Schedules
            training_data = [
                {
                    "code": "LT-TOP-001",
                    "name": "Basic Communication",
                    "target_level": "Staff",
                },
                {
                    "code": "LT-TOP-002",
                    "name": "Leadership Development",
                    "target_level": "Manager",
                },
            ]

            for index, item in enumerate(training_data, 1):
                topic, _ = HumancapitalLearningTopic.objects.get_or_create(
                    code=item["code"],
                    defaults={
                        "name": item["name"],
                        "program": program,
                        "delivery_method": "offline",
                        "source_platform": "external",
                        "target_level": item["target_level"],
                        "duration_hours": Decimal("4.00"),
                    },
                )

                start = timezone.now() + timedelta(days=14 + index)

                HumancapitalLearningSchedule.objects.get_or_create(
                    code=f"LT-SCH-{index:03d}",
                    defaults={
                        "name": item["name"],
                        "topic": topic,
                        "training_type": "public",
                        "start_time": start,
                        "end_time": start + timedelta(hours=4),
                        "location_or_link": "Training Room",
                        "trainer_name": "External Trainer",
                        "quota": 20,
                        "schedule_status": "scheduled",
                    },
                )

    print("Seed Learning Tracker selesai.")
    print("Employee:", Employee.objects.count())
    print("Learning Topics:", HumancapitalLearningTopic.objects.count())
    print("Learning Schedules:", HumancapitalLearningSchedule.objects.count())


if __name__ == "__main__":
    run()
