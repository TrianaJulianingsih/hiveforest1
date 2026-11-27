import calendar
from datetime import date

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone

from apps.humancapital.models.employee_models import Employee
from apps.humancapital.models.learning_models import HumancapitalLearningCompletion


@login_required
def learning_achievements(request):
    today = timezone.localdate()
    try:
        selected_year = int(request.GET.get('year', today.year))
    except (TypeError, ValueError):
        selected_year = today.year
    if not 2000 <= selected_year <= today.year + 5:
        selected_year = today.year

    selected_month = request.GET.get('month', 'all')
    if selected_month != 'all' and selected_month not in [str(i) for i in range(1, 13)]:
        selected_month = 'all'

    employee = Employee.objects.filter(user=request.user).first()
    qs = HumancapitalLearningCompletion.objects.none()
    if employee:
        qs = (HumancapitalLearningCompletion.objects
              .select_related('enrollment__schedule__topic', 'enrollment__employee')
              .filter(enrollment__employee=employee, is_passed=True,
                      enrollment__approval_status='approved',
                      enrollment__schedule__isnull=False,
                      enrollment__schedule__end_time__lte=timezone.now()))

    # Use schedule end date as completion date until a certificate-issued date is modeled.
    qs = qs.filter(enrollment__schedule__end_time__year=selected_year)
    certificates_this_year = qs.count()
    if selected_month != 'all':
        qs = qs.filter(enrollment__schedule__end_time__month=int(selected_month))
    qs = qs.order_by('-enrollment__schedule__end_time')

    certificates = []
    for completion in qs:
        enrollment = completion.enrollment
        schedule = enrollment.schedule
        certificates.append({
            'employee_name': employee.name or request.user.get_full_name() or request.user.username,
            'topic': schedule.topic.name,
            'score': completion.final_score if completion.final_score is not None else '-',
            'date': timezone.localtime(schedule.end_time).date(),
            'code': enrollment.code,
        })

    return render(request, 'learning_tracker/karyawan/learning_achievements.html', {
        'certificates': certificates,
        'latest_certificates': certificates[:6],
        'total_certificates': len(certificates),
        'certificates_this_year': certificates_this_year,
        'selected_year': selected_year,
        'selected_month': selected_month,
        'selected_month_label': calendar.month_name[int(selected_month)] if selected_month != 'all' else '',
        'year_options': range(today.year - 3, today.year + 2),
        'month_options': [{'value': str(i), 'label': calendar.month_name[i]} for i in range(1, 13)],
    })

@login_required
def learning_leaderboard(request):
    return render(
        request,
        "learning_tracker/karyawan/leaderboard.html"
    )