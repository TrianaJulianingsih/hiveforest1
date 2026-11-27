from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def learning_track_my_idp(request):
    user = request.user

    employee_name = (
        user.get_full_name().strip()
        or user.username
    )

    context = {
        # Profil karyawan
        "employee_name": employee_name,
        "employee_initial": employee_name[0].upper(),
        "employee_nip": "-",
        "employee_position": "-",
        "employee_location": "-",

        # Statistik IDP
        "total_training": 0,
        "total_ecourse": 0,
        "remedial_count": 0,
        "completed_count": 0,

        # Daftar training dan e-course
        "scheduled_trainings": [],
        "ecourses": [],

        # URL Otsukapedia
        "otsukapedia_url": None,
    }

    return render(
        request,
        "learning_tracker/karyawan/track_my_idp.html",
        context,
    )