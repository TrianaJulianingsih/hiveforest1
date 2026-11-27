# ╔════════════════════════════════════════════════════════════╗
# ║  Name: BranchStock URLs                                    ║
# ║  Type: URL Configuration                                    ║
# ║  Purpose: Routing for Branch Stock feature                  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/urls/branch_stock_urls.py                  ║
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝

from django.urls import path
from apps.bom.views.branch_stock_views import (
    branch_stock_list,
    BranchStockAjaxDatatable,
    branch_stock_create,
    branch_stock_detail,
    branch_stock_update,
    branch_stock_delete,
    branch_stock_export,
)

app_name = "branch_stock"

urlpatterns = [
    path("", branch_stock_list, name="branch_stock_list"),
    path("data/", BranchStockAjaxDatatable.as_view(), name="branch_stock_data"),
    path("add/", branch_stock_create, name="branch_stock_add"),
    path("<int:pk>/", branch_stock_detail, name="branch_stock_detail"),
    path("<int:pk>/edit/", branch_stock_update, name="branch_stock_edit"),
    path("<int:pk>/delete/", branch_stock_delete, name="branch_stock_delete"),
    path("export/", branch_stock_export, name="branch_stock_export"),
]
