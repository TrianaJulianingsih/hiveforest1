from django.urls import path
from apps.base.views.missing_data_views import download_missing_data
from apps.base.views.console_views import translation_console
from apps.base.views.version_views import version_history, admin_version_history
from apps.base.views.autocomplete_views import autocomplete_view
from apps.base.views.click_log_views import log_click
from apps.base.models.people_models import Prefix, Suffix
from apps.base.views.access_matrix_views import AccessMatrix
from apps.base.views.group_views import GroupAjax, GroupDelete, GroupDetailView, GroupFormView, GroupList, GroupMembersUpdate, GroupQuickCreate, GroupToggleActive
from apps.base.views.role_views import RoleAjax, RoleDetailView, RoleFormView, RoleList, RoleQuickCreate, RoleSoftDelete
from apps.base.views.user_console_views import RoleAccessPreview, UserAjax, UserConsoleFormView, UserDelete, UserDetailView, UserList, UserQuickCreate, UserSendCredentials, UserToggleActive
from apps.base.views.console_transfer_views import (
    ConsoleImportTemplate, GroupExport, GroupImport, RoleExport, RoleImport, UserExport, UserImport,
)
from apps.cms.models import ApplicationList, MenuItem, ModuleList

urlpatterns = [
    path("log-click/", log_click, name="log_click"),
    path("download_missing_data/", download_missing_data, name="download_missing_data"),
    path("translations/", translation_console, name="translation_console"),
    path(
        "version-history/", version_history, name="version_history"
    ),  # FaisalS | Version History App
    path('prefix-autocomplete/', autocomplete_view(Prefix).as_view(), name='prefix-autocomplete'),
    path('suffix-autocomplete/', autocomplete_view(Suffix).as_view(), name='suffix-autocomplete'),

    # User Access | Role management (combined Role + Access form)
    path('application-autocomplete/', autocomplete_view(ApplicationList).as_view(), name='application-autocomplete'),
    path('module-autocomplete/', autocomplete_view(ModuleList, search_fields=['name', 'code']).as_view(), name='module-autocomplete'),
    path('menu-autocomplete/', autocomplete_view(MenuItem, search_fields=['name', 'code']).as_view(), name='menu-autocomplete'),
    path("roles/", RoleList.as_view(), name="role_list"),
    path("roles/ajax/", RoleAjax.as_view(), name="role_list_ajax"),
    path("roles/add/", RoleFormView.as_view(), name="role_create"),
    path("roles/export/", RoleExport.as_view(), name="role_export"),
    path("roles/import/", RoleImport.as_view(), name="role_import"),
    path("roles/import/template/", ConsoleImportTemplate.as_view(importer=RoleImport), name="role_import_template"),
    path("roles/quick-create/", RoleQuickCreate.as_view(), name="role_quick_create"),
    path("roles/<int:pk>/", RoleDetailView.as_view(), name="role_detail"),
    path("roles/<int:pk>/edit/", RoleFormView.as_view(), name="role_edit"),
    path("roles/<int:pk>/soft-delete/", RoleSoftDelete.as_view(), name="role_delete"),

    # User Access | Group management
    path("groups/", GroupList.as_view(), name="group_list"),
    path("groups/ajax/", GroupAjax.as_view(), name="group_list_ajax"),
    path("groups/add/", GroupFormView.as_view(), name="group_create"),
    path("groups/export/", GroupExport.as_view(), name="group_export"),
    path("groups/import/", GroupImport.as_view(), name="group_import"),
    path("groups/import/template/", ConsoleImportTemplate.as_view(importer=GroupImport), name="group_import_template"),
    path("groups/quick-create/", GroupQuickCreate.as_view(), name="group_quick_create"),
    path("groups/<int:pk>/", GroupDetailView.as_view(), name="group_detail"),
    path("groups/<int:pk>/members/", GroupMembersUpdate.as_view(), name="group_members_update"),
    path("groups/<int:pk>/edit/", GroupFormView.as_view(), name="group_edit"),
    path("groups/<int:pk>/delete/", GroupDelete.as_view(), name="group_delete"),
    path("groups/<int:pk>/toggle-active/", GroupToggleActive.as_view(), name="group_toggle_active"),

    # User Access | User management (Add User wizard)
    path("users/", UserList.as_view(), name="user_list"),
    path("users/ajax/", UserAjax.as_view(), name="user_list_ajax"),
    path("users/add/", UserConsoleFormView.as_view(), name="user_create"),
    path("users/export/", UserExport.as_view(), name="user_export"),
    path("users/import/", UserImport.as_view(), name="user_import"),
    path("users/import/template/", ConsoleImportTemplate.as_view(importer=UserImport), name="user_import_template"),
    path("users/quick-create/", UserQuickCreate.as_view(), name="user_quick_create"),
    path("users/<int:pk>/", UserDetailView.as_view(), name="user_detail"),
    path("users/<int:pk>/edit/", UserConsoleFormView.as_view(), name="user_edit"),
    path("users/<int:pk>/toggle-active/", UserToggleActive.as_view(), name="user_toggle_active"),
    path("users/<int:pk>/send-credentials/", UserSendCredentials.as_view(), name="user_send_credentials"),
    path("users/<int:pk>/delete/", UserDelete.as_view(), name="user_delete"),
    path("users/role-access-preview/", RoleAccessPreview.as_view(), name="role_access_preview"),

    # User Access | Access matrix (read-only audit view)
    path("access/", AccessMatrix.as_view(), name="access_matrix"),
]
