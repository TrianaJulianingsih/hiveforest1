from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import render

TRAININGS = [
    {
        "code": "ID-0001",
        "name": "Leadership Essentials 2026",
        "type": "Leadership",
        "target_level": "Public",
        "date": "12 Oktober 2026",
        "date_iso": "2026-10-12",
        "participants": "15/30",
        "participants_count": 30,
        "status": "Active",
    },
    {
        "code": "ID-0002",
        "name": "Effective Communication",
        "type": "Soft Skills",
        "target_level": "Public",
        "date": "18 Oktober 2026",
        "date_iso": "2026-10-18",
        "participants": "18/30",
        "participants_count": 30,
        "status": "Active",
    },
    {
        "code": "ID-0003",
        "name": "Data Analysis Fundamentals",
        "type": "Technical",
        "target_level": "Supervisor",
        "date": "25 Oktober 2026",
        "date_iso": "2026-10-25",
        "participants": "12/25",
        "participants_count": 25,
        "status": "Inactive",
    },
    {
        "code": "ID-0004",
        "name": "Time Management",
        "type": "Soft Skills",
        "target_level": "Public",
        "date": "2 November 2026",
        "date_iso": "2026-11-02",
        "participants": "20/30",
        "participants_count": 30,
        "status": "Active",
    },
    {
        "code": "ID-0005",
        "name": "Project Management",
        "type": "Management",
        "target_level": "Human Resources",
        "date": "9 November 2026",
        "date_iso": "2026-11-09",
        "participants": "14/25",
        "participants_count": 25,
        "status": "Active",
    },
    {
        "code": "ID-0006",
        "name": "Cybersecurity Awareness",
        "type": "Technical",
        "target_level": "Public",
        "date": "16 November 2026",
        "date_iso": "2026-11-16",
        "participants": "25/40",
        "participants_count": 40,
        "status": "Active",
    },
]
@login_required
def learning_training_management(request):

    if not request.user.is_staff:
        raise PermissionDenied(
            "Only authorized admin users can access this page."
        )

    return render(
        request,
        "learning_tracker/admin/training_management.html",
        {"trainings": TRAININGS},
    )
@login_required
def learning_create_offline_training(request):

    if not request.user.is_staff:
        raise PermissionDenied(
            "Only authorized admin users can access this page."
        )

    return render(
        request,
        "learning_tracker/admin/create_offline_training.html",
    )
@login_required
def learning_create_self_paced_training(request):

    if not request.user.is_staff:
        raise PermissionDenied(
            "Only authorized admin users can access this page."
        )

    return render(
        request,
        "learning_tracker/admin/create_self_paced_training.html",
    )
@login_required
def learning_edit_training(request, training_code):

    if not request.user.is_staff:
        raise PermissionDenied(
            "Only authorized admin users can access this page."
        )

    selected = next(
        (
            training
            for training in TRAININGS
            if training["code"] == training_code
        ),
        None,
    )

    if selected is None:
        raise Http404("Training not found.")
    training = {
        **selected,
        "training_type": "Internal Training",
        "program": "Individual Development Plan",
        "trainer": "Dr. Bima Arya, M.M",
        "duration": 6,
        "program_link": "https://example.com",
        "start_time": "07:00",
        "end_time": "10:00",
        "description": selected["name"],
    }

    return render(
        request,
        "learning_tracker/admin/edit_training.html",
        {"training": training},
    )
