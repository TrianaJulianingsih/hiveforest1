from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def learning_spica_training(request):
    return render(
        request,
        "learning_tracker/karyawan/spica_training.html"
    )