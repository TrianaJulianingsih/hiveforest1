from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def learning_track_my_spica(request):
    employee_name = (
        request.user.get_full_name()
        or request.user.username
    )

    context = {
        "employee_name": employee_name,
        "employee_nip": None,
        "employee_position": None,
        "employee_location": None,
        "total_program": 0,
        "completed_program": 0,
        "spica_programs": [],
    }

    return render(
        request,
        "learning_tracker/karyawan/track_my_spica.html",
        context,
    )