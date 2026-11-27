from django.urls import path
from apps.base.views.home_views import home

urlpatterns = [
    path('', home, name='home'),
]