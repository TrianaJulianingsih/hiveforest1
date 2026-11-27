from django.contrib.auth.decorators import login_required
from django.shortcuts import render


@login_required
def learning_training_schedule(request):
    training_agendas = [
        {"date": "2026-10-18", "type": "Onsite", "title": "Lead with Impact", "time": "09.00 - 12.00", "location": "Meeting Room Sakura", "trainer": "Azriel Hardi", "duration": "3 hours"},
        {"date": "2026-10-18", "type": "Online", "title": "Lead with Impact", "time": "09.00 - 12.00", "location": "Microsoft Teams", "trainer": "Azriel Hardi", "duration": "3 hours"},
        {"date": "2026-10-24", "type": "Onsite", "title": "Effective Communication", "time": "13.00 - 15.00", "location": "Meeting Room Sakura", "trainer": "Azriel Hardi", "duration": "2 hours"},
        {"date": "2026-11-05", "end_date": "2026-11-07", "type": "Online", "title": "Data Analysis Fundamentals", "time": "09.00 - 11.00", "location": "Microsoft Teams", "trainer": "Azriel Hardi", "duration": "2 hours"},
        {"date": "2027-01-12", "end_date": "2027-01-14", "type": "Onsite", "title": "Leadership Development", "time": "09.00 - 16.00", "location": "Meeting Room Sakura", "trainer": "Azriel Hardi", "duration": "7 hours"},
    ]
    return render(request, "learning_tracker/karyawan/training_schedule.html", {
        "training_agendas": training_agendas,
        "calendar_year": 2026,
        "calendar_month": 11,
    })
