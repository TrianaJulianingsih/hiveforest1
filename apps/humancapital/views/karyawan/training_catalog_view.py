from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from apps.humancapital.models.learning_models import (
    HumancapitalLearningSchedule,
)


@login_required
def learning_training_catalog(request):
    schedules = (
        HumancapitalLearningSchedule.objects
        .select_related("topic__program__category")
        .filter(
            training_type="public",
            schedule_status="scheduled",
            start_time__gt=timezone.now(),
        )
        .order_by("start_time")
    )

    trainings = []

    for schedule in schedules:
        topic = schedule.topic
        program = topic.program
        category = program.category

        registered_count = schedule.enrollments.exclude(
            approval_status__in=["rejected", "cancelled"]
        ).count()

        available_seats = max(
            schedule.quota - registered_count, 0
        )

        trainings.append({
            "id": schedule.id,
            "title": topic.name,
            "category": category.name,
            "date": timezone.localtime(schedule.start_time).date(),
            "time": (
                f"{timezone.localtime(schedule.start_time):%H:%M}"
                f" - "
                f"{timezone.localtime(schedule.end_time):%H:%M}"
            ),
            "trainer": schedule.trainer_name,
            "seats": available_seats,
        })

    categories = sorted({
        training["category"]
        for training in trainings
    })

    return render(
        request,
        "learning_tracker/karyawan/training_catalog.html",
        {
            "trainings": trainings,
            "categories": categories,
        },
    )
