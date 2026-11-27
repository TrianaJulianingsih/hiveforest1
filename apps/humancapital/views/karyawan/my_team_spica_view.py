
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.humancapital.models.employee_models import Employee


@login_required
def learning_my_team_spica(request):
    employee = (
        Employee.objects
        .select_related("employee_level")
        .filter(user=request.user)
        .first()
    )

    context = {
        "employee": employee,
        "direct_team": [],
        "all_team": [],
        "direct_team_count": 0,
        "all_team_count": 0,
        "passing_score": 80,
        "target_program": 1,
    }

    return render(
        request,
        "learning_tracker/karyawan/my_team_spica.html",
        context,
    )
