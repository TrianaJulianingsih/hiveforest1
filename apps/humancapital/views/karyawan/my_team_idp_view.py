
from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from apps.humancapital.models.employee_models import Employee


@login_required
def learning_my_team_idp(request):
    employee = (
        Employee.objects
        .select_related("employee_level")
        .filter(user=request.user)
        .first()
    )

    context = {
        "employee": employee,
        "employee_name": (
            employee.name if employee
            else request.user.get_full_name() or request.user.username
        ),
        "employee_nip": employee.code if employee else "-",
        "employee_position": "-",
        "employee_department": "-",
        "direct_team": [],
        "all_team": [],
        "direct_team_count": 0,
        "all_team_count": 0,
    }

    return render(
        request,
        "learning_tracker/karyawan/my_team_idp.html",
        context,
    )
