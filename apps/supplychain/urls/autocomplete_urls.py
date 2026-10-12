from django.urls import path
from apps.supplychain.views.autocompletes_views import BranchAutocomplete

urlpatterns = [
    path('branch-autocomplete/', BranchAutocomplete.as_view(), name='branch-autocomplete'),
]