from django.urls import path
from apps.humancapital.views.learning_tracker_views import learning_dashboard, learning_user_dashboard
from apps.humancapital.views.karyawan.spica_training_view import learning_spica_training
from apps.humancapital.views.karyawan.training_schedule_view import learning_training_schedule
from apps.humancapital.views.karyawan.my_training_view import learning_my_training
from apps.humancapital.views.karyawan.spica_training_view import learning_spica_training
from apps.humancapital.views.karyawan.track_my_spica_view import learning_track_my_spica
from apps.humancapital.views.karyawan.training_catalog_view import learning_training_catalog
from apps.humancapital.views.karyawan.idp_training_view import learning_idp_training
from apps.humancapital.views.karyawan.track_my_idp_view import learning_track_my_idp
from apps.humancapital.views.karyawan.my_team_spica_view import learning_my_team_spica
from apps.humancapital.views.karyawan.my_team_idp_view import learning_my_team_idp
from apps.humancapital.views.karyawan.learning_achievements_views import (learning_achievements, learning_leaderboard)  
from apps.humancapital.views.admin.training_management_views import (learning_training_management, learning_create_offline_training, learning_create_self_paced_training, learning_edit_training)

urlpatterns = [
    path('dashboard/', learning_dashboard, name='learning_dashboard'),
    path("user/dashboard/", learning_user_dashboard, name="learning_user_dashboard",),
    path("user/spica-training/", learning_spica_training, name="learning_spica_training",),
    path("user/my-training/", learning_my_training, name="learning_my_training",),
    path("user/training-schedule/", learning_training_schedule, name="learning_training_schedule",),
    path("user/track-my-spica/", learning_track_my_spica, name="learning_track_my_spica",),
    path("user/training-catalog/", learning_training_catalog, name="learning_training_catalog",),
    path("user/idp-training/", learning_idp_training, name="learning_idp_training",),
    path("user/track-my-idp/", learning_track_my_idp, name="learning_track_my_idp",),
    path("user/my-team-spica/", learning_my_team_spica, name="learning_my_team_spica",),
    path("user/my-team-idp/", learning_my_team_idp, name="learning_my_team_idp",),
    path("user/achievements/", learning_achievements, name="learning_achievements",),
    path("user/leaderboard/", learning_leaderboard, name="learning_leaderboard",),
    path("admin/training-management/", learning_training_management, name="learning_training_management",),
    path("admin/training-management/offline/create/", learning_create_offline_training, name="learning_create_offline_training",),
    path("admin/training-management/self-paced/create/", learning_create_self_paced_training, name="learning_create_self_paced_training",),
    path("admin/training-management/<str:training_code>/edit/", learning_edit_training, name="learning_edit_training",),
    path("user/leaderboard/", learning_leaderboard, name="learning_leaderboard"),
]
