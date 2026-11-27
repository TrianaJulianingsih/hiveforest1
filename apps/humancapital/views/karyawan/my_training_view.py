from django.contrib.auth.decorators import login_required
from django.shortcuts import render

@login_required
def learning_my_training(request):
    employee_name = request.user.get_full_name() or request.user.username

    return render(
        request,
        "learning_tracker/karyawan/my_training.html",
        {"employee_name": employee_name}
    )