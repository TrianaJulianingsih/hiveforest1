
from datetime import datetime, timedelta

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.utils import timezone
from apps.humancapital.models.learning_models import (
    HumancapitalLearningSchedule,
)


@login_required
def learning_dashboard(request):
    today = timezone.localdate()

    try:
        selected_year = int(request.GET.get("year", today.year))
    except (ValueError, TypeError):
        selected_year = today.year

    year_options = range(today.year - 2, today.year + 3)

    # Dummy registration trend (January - December)
    month_labels = [
        "Jan", "Feb", "Mar", "Apr", "May", "Jun",
        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"
    ]

    month_values = [
        12, 18, 15, 24, 32, 28,
        35, 42, 38, 45, 30, 20
    ]

    # Dummy recent approvals
    recent_approvals = [
        {
            "employee": "Andi Pratama",
            "cat": today - timedelta(days=1),
            "schedule": None,
            "external_topic_title": "Leadership Development",
            "code": "ENR-001",
            "approval_status": "approved",
        },
        {
            "employee": "Siti Rahmawati",
            "cat": today - timedelta(days=2),
            "schedule": None,
            "external_topic_title": "Effective Communication",
            "code": "ENR-002",
            "approval_status": "pending",
        },
        {
            "employee": "Budi Santoso",
            "cat": today - timedelta(days=3),
            "schedule": None,
            "external_topic_title": "Data Analysis Fundamentals",
            "code": "ENR-003",
            "approval_status": "rejected",
        },
    ]

    # Dummy upcoming schedules
    upcoming_schedules = [
        {
            "topic": {"name": "Effective Communication"},
            "start_time": timezone.now() + timedelta(days=2),
            "end_time": timezone.now() + timedelta(days=2, hours=2),
            "location_or_link": "Meeting Room A",
            "training_type": "offline",
        },
        {
            "topic": {"name": "Leadership Development"},
            "start_time": timezone.now() + timedelta(days=4),
            "end_time": timezone.now() + timedelta(days=4, hours=2),
            "location_or_link": "Microsoft Teams",
            "training_type": "online",
        },
    ]

    context = {
        "selected_year": selected_year,
        "year_options": year_options,
        "total_training": 24,
        "total_participants": 156,
        "new_registrations": 18,
        "ongoing_training": 5,
        "total_registrations": sum(month_values),
        "month_labels": month_labels,
        "month_values": month_values,
        "approved": 120,
        "pending": 25,
        "rejected": 11,
        "other": 0,
        "recent_approvals": recent_approvals,
        "upcoming_schedules": upcoming_schedules,
    }
    context.update({
        "total_training": 128,
        "total_participants": 1248,
        "new_registrations": 86,
        "ongoing_training": 14,

        "month_labels": ["Mei", "Jun", "Jul", "Agu", "Sep", "Okt"],
        "month_values": [42, 84, 99, 112, 150, 160],
        "total_registrations": 684,

        "approved": 112,
        "pending": 48,
        "rejected": 24,
        "other": 0,

        # Training By Type
        "training_types": [
            {"label": "Online", "count": 34, "percentage": 91},
            {"label": "Inclass", "count": 34, "percentage": 89},
            {"label": "Eksternal", "count": 34, "percentage": 88},
        ],

        # Department Performance
        "department_performance": [
            {
                "name": "Human Resources",
                "participants": 354,
                "percentage": 94,
            },
            {
                "name": "Finance",
                "participants": 210,
                "percentage": 87,
            },
            {
                "name": "Sales",
                "participants": 286,
                "percentage": 82,
            },
            {
                "name": "Supply Chain",
                "participants": 198,
                "percentage": 78,
            },
        ],

        # Top Performing Participants
        "top_participants": [
            {
                "name": "Employee A",
                "post_test": 95,
                "pre_test": 95,
                "completion": "100%",
                "attendance": "100%",
                "score": 97.5,
            },
            {
                "name": "Employee B",
                "post_test": 92,
                "pre_test": 88,
                "completion": "100%",
                "attendance": "100%",
                "score": 94.0,
            },
            {
                "name": "Employee C",
                "post_test": 90,
                "pre_test": 85,
                "completion": "100%",
                "attendance": "100%",
                "score": 92.5,
            },
            {
                "name": "Employee D",
                "post_test": 88,
                "pre_test": 82,
                "completion": "100%",
                "attendance": "100%",
                "score": 90.0,
            },
            {
                "name": "Employee E",
                "post_test": 85,
                "pre_test": 80,
                "completion": "100%",
                "attendance": "100%",
                "score": 87.5,
            },
        ],
    })


    return render(
        request,
        "learning_tracker/admin/dashboard.html",
        context,
    )
    

@login_required
def learning_user_dashboard(request):
    # Dummy data: replace with ORM queries when the database integration is ready.
    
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

    public_trainings = []

    for schedule in schedules:
        registered_count = schedule.enrollments.exclude(
            approval_status__in=["rejected", "cancelled"]
        ).count()

        available_seats = max(
            schedule.quota - registered_count, 0
        )

        start = timezone.localtime(schedule.start_time)
        end = timezone.localtime(schedule.end_time)

        public_trainings.append({
            "id": schedule.id,
            "title": schedule.topic.name,
            "date": start.strftime("%d %B %Y"),
            "time": f"{start:%H.%M} - {end:%H.%M}",
            "trainer": schedule.trainer_name,
            "seats": available_seats,
            "category": schedule.topic.delivery_method.title(),
            "image_url": "",
        })

    context = {
        "display_name": request.user.first_name or request.user.username.title(),
        "training_complete": 18,
        "learning_hours": 42.5,
        "average_score": 88.4,
        "not_completed": 3,
        "training_growth": 28.6,
        "training_scores": [
            {
                "name": "Communication",
                "score": 95,
                "color": "#e96367",
            },
            {
                "name": "Leadership",
                "score": 85,
                "color": "#91a8ee",
            },
            {
                "name": "Data Analysis",
                "score": 78,
                "color": "#d5d5d5",
            },
            {
                "name": "Time Management",
                "score": 90,
                "color": "#e96367",
            },
        ],
        "grade_summary": [
            {"label": "Completed", "range": "90–100", "count": 7, "color": "#ff5379"},
            {"label": "Remedial", "range": "80–89", "count": 7, "color": "#ffbd4a"},
            {"label": "Not Completed", "range": "0–79", "count": 3, "color": "#bfbfbf"},
        ],
        "public_trainings": public_trainings,
        "overall_performance": 92.5,
    }
    return render(request, "learning_tracker/karyawan/user_dashboard.html", context)

