from django.urls import path
from apps.supplychain.views.order_views import (
    order_list,
    order_add,
    order_edit,
    order_view,
    order_details,
    order_delete,
)
from apps.supplychain.views.scm_views import get_branches, get_ordertypes
from apps.supplychain.views.dash_dist_views import (
    dash_mupstock,
    dash_facdo,
    dash_distpo,
    dash_facstock,
)
from apps.supplychain.views.matching_orders_views import matching_orders
from apps.supplychain.views.sync_views import sync_stocks, import_stftp
from apps.supplychain.views.qad_sync_views import (
    qad_sync,
    qad_sync_frontend,
    qad_sync_data,
)
from apps.supplychain.views.qad_sd_views import QadSdData, qad_sd_lines, qad_sd_list
from apps.supplychain.views.branch_views import (
    BranchCreateView,
    BranchDeleteView,
    BranchListView,
    BranchUpdateView,
)
from apps.supplychain.views.purchase_order_views import (
    PurchaseOrderListView,
    PurchaseOrderDetailView,
    PurchaseOrderCreateView,
    PurchaseOrderUpdateView,
    PurchaseOrderDeleteView,
    PurchaseOrderImportView,
    PurchaseOrderTemplateView,
    get_next_purchase_order_numbers,
)
from apps.supplychain.views.incoterm_views import (
    IncotermListView,
    IncotermCreateView,
    IncotermUpdateView,
    IncotermDeleteView,
)
from apps.supplychain.views.customer_views import (
    CustomerListView,
    CustomerDetailView,
    CustomerCreateView,
    CustomerUpdateView,
    CustomerDeleteView,
    CustomerAddressListView,
    CustomerAddressCreateView,
    CustomerAddressUpdateView,
    CustomerAddressDeleteView,
    CustomerContactListView,
    CustomerContactCreateView,
    CustomerContactUpdateView,
    CustomerContactDeleteView,
)

app_name = "supplychain"

urlpatterns = [
    path("sync/stocks", sync_stocks, name="sync_stocks"),
    path("import/stftp", import_stftp, name="import_stftp"),
    path("manufacturing/qad-sync/", qad_sync, name="qad_sync"),
    path("manufacturing/qad-sync/frontend/", qad_sync_frontend, name="qad_sync_frontend"),
    path("manufacturing/qad-sync/data/", qad_sync_data, name="qad_sync_data"),
    path("manufacturing/qad/<slug:dataset>/", qad_sd_list, name="qad_sd_list"),
    path("manufacturing/qad/<slug:dataset>/data/", QadSdData.as_view(), name="qad_sd_data"),
    path("manufacturing/qad/<slug:dataset>/<path:pk>/lines/", qad_sd_lines, name="qad_sd_lines"),
    path("matching-orders/", matching_orders, name="matching_orders"),
    path("orders/", order_list, name="order_list"),
    path("orders/add/", order_add, name="order_add"),
    path("orders/edit/<int:pk>/", order_edit, name="order_edit"),
    path("orders/view/<int:pk>/", order_view, name="order_view"),
    path("orders/details/<int:pk>/", order_details, name="order_details"),
    path("orders/delete/<int:pk>/", order_delete, name="order_delete"),
    path("orders/<int:pk>/delete/", order_delete, name="order_delete_alt"),
    path("get-branches/", get_branches, name="get_branches"),
    path("get-ordertypes/", get_ordertypes, name="get_ordertypes"),
    path("bi/dashboard/mupstock/", dash_mupstock, name="dash_mupstock"),
    path("bi/dashboard/facdo/", dash_facdo, name="dash_facdo"),
    path("bi/dashboard/facstock/", dash_facstock, name="dash_facstock"),
    path("bi/dashboard/distpo/", dash_distpo, name="dash_distpo"),
    # Branch Module URLs
    path("distribution/branches/", BranchListView.as_view(), name="branch_list"),
    path("distribution/branches/add/", BranchCreateView.as_view(), name="branch_add"),
    path(
        "distribution/branches/<int:pk>/edit/",
        BranchUpdateView.as_view(),
        name="branch_edit",
    ),
    path(
        "distribution/branches/<int:pk>/delete/",
        BranchDeleteView.as_view(),
        name="branch_delete",
    ),
    # Purchase Order Master URLs
    path("purchase-orders/", PurchaseOrderListView.as_view(), name="purchase_order_list"),
    path("purchase-orders/add/", PurchaseOrderCreateView.as_view(), name="purchase_order_add"),
    path("purchase-orders/import/", PurchaseOrderImportView.as_view(), name="purchase_order_import"),
    path("purchase-orders/template/", PurchaseOrderTemplateView.as_view(), name="purchase_order_template"),
    path("purchase-orders/<int:pk>/", PurchaseOrderDetailView.as_view(), name="purchase_order_detail"),
    path("purchase-orders/<int:pk>/edit/", PurchaseOrderUpdateView.as_view(), name="purchase_order_edit"),
    path("purchase-orders/<int:pk>/delete/", PurchaseOrderDeleteView.as_view(), name="purchase_order_delete"),
    # Master Customer URLs (Export Module)
    path("customers/", CustomerListView.as_view(), name="customer_list"),
    path("customers/add/", CustomerCreateView.as_view(), name="customer_add"),
    path("customers/<int:pk>/", CustomerDetailView.as_view(), name="customer_detail"),
    path("customers/<int:pk>/edit/", CustomerUpdateView.as_view(), name="customer_edit"),
    path("customers/<int:pk>/delete/", CustomerDeleteView.as_view(), name="customer_delete"),
    # Customer Address URLs
    path("customer-addresses/", CustomerAddressListView.as_view(), name="customer_address_list"),
    path("customer-addresses/add/", CustomerAddressCreateView.as_view(), name="customer_address_add"),
    path("customer-addresses/<int:pk>/edit/", CustomerAddressUpdateView.as_view(), name="customer_address_edit"),
    path("customer-addresses/<int:pk>/delete/", CustomerAddressDeleteView.as_view(), name="customer_address_delete"),
    # Customer Contact URLs
    path("customer-contacts/", CustomerContactListView.as_view(), name="customer_contact_list"),
    path("customer-contacts/add/", CustomerContactCreateView.as_view(), name="customer_contact_add"),
    path("customer-contacts/<int:pk>/edit/", CustomerContactUpdateView.as_view(), name="customer_contact_edit"),
    path("customer-contacts/<int:pk>/delete/", CustomerContactDeleteView.as_view(), name="customer_contact_delete"),
    # Master Incoterm URLs (Export Module)
    path("incoterms/", IncotermListView.as_view(), name="incoterm_list"),
    path("incoterms/add/", IncotermCreateView.as_view(), name="incoterm_add"),
    path("incoterms/<int:pk>/edit/", IncotermUpdateView.as_view(), name="incoterm_edit"),
    path("incoterms/<int:pk>/delete/", IncotermDeleteView.as_view(), name="incoterm_delete"),
    # Purchase Order AJAX API
    path(
        "api/purchase-orders/next-numbers/",
        get_next_purchase_order_numbers,
        name="purchase_order_next_numbers",
    ),
]
