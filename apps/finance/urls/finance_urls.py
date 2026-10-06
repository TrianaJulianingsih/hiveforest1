from django.urls import path
from apps.finance.views.sync_views import sync_arbalance, sync_arcollection
from apps.finance.views.dashboard_finance_views import dash_arbalance
from apps.finance.views.itemprice_views import (
    ItemPriceListView,
    ItemPriceDataView,
    ItemPriceExportView,
    ItemPriceCreateView,
    ItemPriceUpdateView,
    ItemPriceItemOptions,
    ItemPriceLastPrice,
    ItemPriceUploadView,
    ItemPriceUploadConfirmView,
    ItemPriceUploadResultView,
)
app_name = 'finance'

urlpatterns = [
    path('sync/arbalance/', sync_arbalance, name='sync_arbalance'),
    path('sync/arcollection/', sync_arcollection, name='sync_arcollection'),
    path('bi/dashboard/arbalance/', dash_arbalance, name='dash_arbalance'),

    # <!-- Item Price Module URLs -->
    path(
        'price-module/itemprice/',
        ItemPriceListView.as_view(),
        name='itemprice_list',
    ),
    path(
        'price-module/itemprice/data/',
        ItemPriceDataView.as_view(),
        name='itemprice_data',
    ),
    path(
        'price-module/itemprice/export/',
        ItemPriceExportView.as_view(),
        name='itemprice_export',
    ),
    path(
        'price-module/itemprice/add/',
        ItemPriceCreateView.as_view(),
        name='itemprice_add',
    ),
    path(
        'price-module/itemprice/<int:pk>/edit/',
        ItemPriceUpdateView.as_view(),
        name='itemprice_edit',
    ),
    path(
        'price-module/itemprice/options/items/',
        ItemPriceItemOptions.as_view(),
        name='itemprice_item_options',
    ),
    path(
        'price-module/itemprice/options/last-price/',
        ItemPriceLastPrice.as_view(),
        name='itemprice_last_price',
    ),
    path(
        'price-module/itemprice/upload/',
        ItemPriceUploadView.as_view(),
        name='itemprice_upload',
    ),
    path(
        'price-module/itemprice/upload/confirm/',
        ItemPriceUploadConfirmView.as_view(),
        name='itemprice_upload_confirm',
    ),
    path(
        'price-module/itemprice/upload/result/',
        ItemPriceUploadResultView.as_view(),
        name='itemprice_upload_result',
    ),
    # <!-- // Item Price Module URLs -->
]