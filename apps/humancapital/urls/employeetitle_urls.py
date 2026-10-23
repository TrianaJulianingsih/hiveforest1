# ╔════════════════════════════════════════════════════════════╗
# ║  Name: EmployeeTitle URLs                                  ║
# ║  Type: URL Configuration                                    ║
# ║  Purpose: Routes for Employee Level / Title CRUD operations ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/humancapital/urls/employeetitle_urls.py        ║
# ║  Created: Oct/20-2026 by HiveForest                        ║
# ║  Updates: Oct/20-2026 - Standard CRUD routing              ║
# ╚════════════════════════════════════════════════════════════╝

from django.urls import path
from apps.humancapital.views.employeetitle_views import (
    EmployeeTitleListView,
    EmployeeTitleCreateView,
    EmployeeTitleUpdateView,
    EmployeeTitleDeleteView,
)

urlpatterns = [
    path("employeetitle/", EmployeeTitleListView.as_view(), name="employeetitle_list"),
    path("employeetitle/add/", EmployeeTitleCreateView.as_view(), name="employeetitle_add"),
    path("employeetitle/<int:pk>/edit/", EmployeeTitleUpdateView.as_view(), name="employeetitle_edit"),
    path("employeetitle/<int:pk>/delete/", EmployeeTitleDeleteView.as_view(), name="employeetitle_delete"),
]
