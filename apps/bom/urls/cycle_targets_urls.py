from django.urls import path

from apps.bom.views.cycle_targets_views import (
    CycleTargetCreateView,
    CycleTargetDeleteView,
    CycleTargetImportView,
    CycleTargetListView,
    CycleTargetTemplateDownloadView,
    CycleTargetUpdateView,
)

urlpatterns = [
    path("", CycleTargetListView.as_view(), name="cycle_target_list"),
    path(
        "download-template/",
        CycleTargetTemplateDownloadView.as_view(),
        name="cycle_target_download_template",
    ),
    path("import/", CycleTargetImportView.as_view(), name="cycle_target_import"),
    path("add/", CycleTargetCreateView.as_view(), name="cycle_target_add"),
    path("<int:pk>/edit/", CycleTargetUpdateView.as_view(), name="cycle_target_edit"),
    path(
        "<int:pk>/delete/",
        CycleTargetDeleteView.as_view(),
        name="cycle_target_delete",
    ),
]