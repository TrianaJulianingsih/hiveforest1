from django.urls import path

from apps.humancapital.views import orgm_views as v

# Organization Management console. Status toggles wrap the existing <entity>/<pk>/change-status/ views.
ENTITIES = (
    ("organization", "organizations", v.OrganizationList, v.OrganizationAjax, v.OrganizationDetail,
     v.OrganizationCreate, v.OrganizationUpdate, v.OrganizationDelete, v.OrganizationExport, v.OrganizationToggle),
    ("position", "positions", v.PositionList, v.PositionAjax, v.PositionDetail,
     v.PositionCreate, v.PositionUpdate, v.PositionDelete, v.PositionExport, v.PositionToggle),
    ("employee", "employees", v.EmployeeList, v.EmployeeAjax, v.EmployeeDetail,
     v.EmployeeCreate, v.EmployeeUpdate, v.EmployeeDelete, v.EmployeeExport, v.EmployeeToggle),
    ("assignment", "assignments", v.AssignmentList, v.AssignmentAjax, v.AssignmentDetail,
     v.AssignmentCreate, v.AssignmentUpdate, v.AssignmentDelete, v.AssignmentExport, v.AssignmentToggle),
)

urlpatterns = [
    path("orgm/", v.ConsoleHome.as_view(), name="orgm-home"),
    path("orgm/organogram/", v.Organogram.as_view(), name="orgm-organogram"),
    path("orgm/organogram/data/", v.OrganogramData.as_view(), name="orgm-organogram-data"),
    path("orgm/organogram/version/", v.OrganogramVersion.as_view(), name="orgm-organogram-version"),
    path("orgm/assignments/suggest/", v.AssignmentSuggest.as_view(), name="orgm-assignment-suggest"),
]
for key, plural, list_v, ajax_v, detail_v, create_v, update_v, delete_v, export_v, toggle_v in ENTITIES:
    urlpatterns += [
        path(f"orgm/{plural}/", list_v.as_view(), name=f"orgm-{key}-list"),
        path(f"orgm/{plural}/ajax/", ajax_v.as_view(), name=f"orgm-{key}-ajax"),
        path(f"orgm/{plural}/export/", export_v.as_view(), name=f"orgm-{key}-export"),
        path(f"orgm/{plural}/add/", create_v.as_view(), name=f"orgm-{key}-add"),
        path(f"orgm/{plural}/<int:pk>/", detail_v.as_view(), name=f"orgm-{key}-detail"),
        path(f"orgm/{plural}/<int:pk>/edit/", update_v.as_view(), name=f"orgm-{key}-edit"),
        path(f"orgm/{plural}/<int:pk>/delete/", delete_v.as_view(), name=f"orgm-{key}-delete"),
        path(f"orgm/{plural}/<int:pk>/toggle-status/", toggle_v.as_view(), name=f"orgm-{key}-toggle"),
    ]
