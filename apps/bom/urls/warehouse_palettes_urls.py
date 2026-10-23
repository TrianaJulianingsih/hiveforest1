# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Warehouse Palette URLs                              ║
# ║  Type: URL Configuration                                    ║
# ║  Purpose: Routing for Warehouse Palette operations          ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/bom/urls/warehouse_palettes_urls.py            ║
# ║  Created: Oct/15-2026 by Antigravity                       ║
# ║  Updates: Oct/15-2026 - Added data/ endpoint               ║
# ╚════════════════════════════════════════════════════════════╝

from django.urls import path
from apps.bom.views.warehouse_palettes_views import (
    WarehousePaletteListView,
    WarehousePaletteAjaxDatatable,
    WarehousePaletteCreateView,
    WarehousePaletteUpdateView,
    WarehousePaletteDeleteView,
)

urlpatterns = [
    path("", WarehousePaletteListView.as_view(), name="warehouse_palette_list"),
    path("data/", WarehousePaletteAjaxDatatable.as_view(), name="warehouse_palette_data"),
    path("add/", WarehousePaletteCreateView.as_view(), name="warehouse_palette_add"),
    path(
        "<int:pk>/edit/",
        WarehousePaletteUpdateView.as_view(),
        name="warehouse_palette_edit",
    ),
    path(
        "<int:pk>/delete/",
        WarehousePaletteDeleteView.as_view(),
        name="warehouse_palette_delete",
    ),
]
