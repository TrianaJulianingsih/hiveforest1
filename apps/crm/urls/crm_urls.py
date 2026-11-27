from django.urls import include, path
from apps.crm.views.dashboard_kam_views import dash_kamactivity
from apps.crm.views.dashboard_crm_views import dash_hospital, dash_doctor
from apps.crm.views.visit_target_views import (
    VisitTargetAjaxView,
    VisitTargetCreateYearlyView,
    VisitTargetListView,
    VisitTargetReviseView,
)
from apps.crm.views import kpdm_department_views
from apps.crm.views import kpdm_competitor_views
from apps.crm.views import kpdm_program_views
from apps.crm.views import kpdm_title_views
from apps.crm.views import kpdm_contact_views
from apps.crm.views import kpdm_progress_views
from apps.crm.views import kpdm_assignment_views
from apps.crm.views import kpdm_validation_views
from apps.crm.views import kam_visit_plan_views
from apps.crm.views import kam_actual_visit_views

from apps.crm.views import market_company_views
from apps.crm.views import market_product_views
from apps.base.views.autocomplete_views import autocomplete_view
from apps.analytics.models.iqvia_models import IQV_Product, IQV_Company
from apps.sales.models.product_models import Product
from apps.base.models import Company
from apps.base.models.people_models import Person
app_name = 'crm'  # Optional: Namespace for the app

urlpatterns = [
    path('bi/dashboard/kamactivity/', dash_kamactivity, name='dash_kamactivity'),
    path('bi/dashboard/hospital/', dash_hospital, name='dash_hospital'),
    path('bi/dashboard/doctor/', dash_doctor, name='dash_doctor'),
    
    path('kpdm-visit-target/', VisitTargetListView.as_view(), name='visit-target-list'),
    path('kpdm-visit-target/ajax/', VisitTargetAjaxView.as_view(), name='visit-target-ajax'),
    path('kpdm-visit-target/add/', VisitTargetCreateYearlyView.as_view(), name='visit-target-add'),
    path('kpdm-visit-target/revise/', VisitTargetReviseView.as_view(), name='visit-target-revise'),
    
    # KPDMDepartment URLs
    path('kpdm-department/', kpdm_department_views.List.as_view(), name='kpdmdepartment-list'),
    path('kpdm-department/ajax/', kpdm_department_views.Ajax.as_view(), name='kpdmdepartment-ajax'),
    path('kpdm-department/add/', kpdm_department_views.Create.as_view(), name='kpdmdepartment-add'),
    path('kpdm-department/<int:pk>/edit/', kpdm_department_views.Update.as_view(), name='kpdmdepartment-edit'),
    path('kpdm-department/<int:pk>/detail/', kpdm_department_views.Detail.as_view(), name='kpdmdepartment-detail'),
    path('kpdm-department/<int:pk>/soft-delete/', kpdm_department_views.SoftDel.as_view(), name='kpdmdepartment-soft-delete'),
    path('kpdm-department/<int:pk>/change-status/', kpdm_department_views.change_status, name='kpdmdepartment-change-status'),

    # KPDMCompetitor URLs
    path('kpdm-competitor/', kpdm_competitor_views.List.as_view(), name='kpdmcompetitor-list'),
    path('kpdm-competitor/ajax/', kpdm_competitor_views.Ajax.as_view(), name='kpdmcompetitor-ajax'),
    path('kpdm-competitor/add/', kpdm_competitor_views.Create.as_view(), name='kpdmcompetitor-add'),
    path('kpdm-competitor/<int:pk>/edit/', kpdm_competitor_views.Update.as_view(), name='kpdmcompetitor-edit'),
    path('kpdm-competitor/<int:pk>/detail/', kpdm_competitor_views.Detail.as_view(), name='kpdmcompetitor-detail'),
    path('kpdm-competitor/<int:pk>/soft-delete/', kpdm_competitor_views.SoftDel.as_view(), name='kpdmcompetitor-soft-delete'),
    path('kpdm-competitor/<int:pk>/change-status/', kpdm_competitor_views.change_status, name='kpdmcompetitor-change-status'),

    # KPDMProgram URLs
    path('kpdm-program/', kpdm_program_views.List.as_view(), name='kpdmprogram-list'),
    path('kpdm-program/ajax/', kpdm_program_views.Ajax.as_view(), name='kpdmprogram-ajax'),
    path('kpdm-program/ajax-cascade/', kpdm_program_views.CascadeFilterView.as_view(), name='kpdmprogram-ajax-cascade'),
    path('kpdm-program/add/', kpdm_program_views.Create.as_view(), name='kpdmprogram-add'),
    path('kpdm-program/<int:pk>/edit/', kpdm_program_views.Update.as_view(), name='kpdmprogram-edit'),
    path('kpdm-program/<int:pk>/detail/', kpdm_program_views.Detail.as_view(), name='kpdmprogram-detail'),
    path('kpdm-program/<int:pk>/soft-delete/', kpdm_program_views.SoftDel.as_view(), name='kpdmprogram-soft-delete'),
    path('kpdm-program/<int:pk>/change-status/', kpdm_program_views.change_status, name='kpdmprogram-change-status'),

    # KPDMTitle URLs
    path('kpdm-title/', kpdm_title_views.List.as_view(), name='kpdmtitle-list'),
    path('kpdm-title/ajax/', kpdm_title_views.Ajax.as_view(), name='kpdmtitle-ajax'),
    path('kpdm-title/add/', kpdm_title_views.Create.as_view(), name='kpdmtitle-add'),
    path('kpdm-title/<int:pk>/edit/', kpdm_title_views.Update.as_view(), name='kpdmtitle-edit'),
    path('kpdm-title/<int:pk>/detail/', kpdm_title_views.Detail.as_view(), name='kpdmtitle-detail'),
    path('kpdm-title/<int:pk>/soft-delete/', kpdm_title_views.SoftDel.as_view(), name='kpdmtitle-soft-delete'),
    path('kpdm-title/<int:pk>/change-status/', kpdm_title_views.change_status, name='kpdmtitle-change-status'),

    # KPDMContact URLs
    path('kpdm-contact/', kpdm_contact_views.List.as_view(), name='kpdmcontact-list'),
    path('kpdm-contact/ajax/', kpdm_contact_views.Ajax.as_view(), name='kpdmcontact-ajax'),
    path('kpdm-contact/add/', kpdm_contact_views.Create.as_view(), name='kpdmcontact-add'),
    path('kpdm-contact/person-popup/add/', kpdm_contact_views.PersonPopupCreateView.as_view(), name='person-popup-create'),
    path('kpdm-contact/person-popup/<int:pk>/edit/', kpdm_contact_views.PersonPopupUpdateView.as_view(), name='person-popup-edit'),
    path('kpdm-contact/<int:pk>/edit/', kpdm_contact_views.Update.as_view(), name='kpdmcontact-edit'),
    path('kpdm-contact/<int:pk>/detail/', kpdm_contact_views.Detail.as_view(), name='kpdmcontact-detail'),
    path('kpdm-contact/<int:pk>/soft-delete/', kpdm_contact_views.SoftDel.as_view(), name='kpdmcontact-soft-delete'),
    path('kpdm-contact/<int:pk>/change-status/', kpdm_contact_views.change_status, name='kpdmcontact-change-status'),

    # KPDMProgress URLs
    path('kpdm-progress/', kpdm_progress_views.List.as_view(), name='kpdmprogress-list'),
    path('kpdm-progress/ajax/', kpdm_progress_views.Ajax.as_view(), name='kpdmprogress-ajax'),
    path('kpdm-progress/add/', kpdm_progress_views.Create.as_view(), name='kpdmprogress-add'),
    path('kpdm-progress/<int:pk>/edit/', kpdm_progress_views.Update.as_view(), name='kpdmprogress-edit'),
    path('kpdm-progress/<int:pk>/detail/', kpdm_progress_views.Detail.as_view(), name='kpdmprogress-detail'),
    path('kpdm-progress/<int:pk>/soft-delete/', kpdm_progress_views.SoftDel.as_view(), name='kpdmprogress-soft-delete'),
    path('kpdm-progress/<int:pk>/change-status/', kpdm_progress_views.change_status, name='kpdmprogress-change-status'),

    # KPDMAssignment URLs
    path('kpdm-assignment/', kpdm_assignment_views.List.as_view(), name='kpdmassignment-list'),
    path('kpdm-assignment/ajax/', kpdm_assignment_views.Ajax.as_view(), name='kpdmassignment-ajax'),
    path('kpdm-assignment/add/', kpdm_assignment_views.Create.as_view(), name='kpdmassignment-add'),
    path('kpdm-assignment/contact-popup/add/', kpdm_assignment_views.ContactPopupCreateView.as_view(), name='contact-popup-create'),
    path('kpdm-competitor/company-popup/add/', kpdm_competitor_views.CompanyPopupCreateView.as_view(), name='company-popup-create'),
    path('kpdm-competitor/market-product-popup/add/', kpdm_competitor_views.MarketProductPopupCreateView.as_view(), name='market-product-popup-create'),
    path('kpdm-assignment/<int:pk>/edit/', kpdm_assignment_views.Update.as_view(), name='kpdmassignment-edit'),
    path('kpdm-assignment/<int:pk>/detail/', kpdm_assignment_views.Detail.as_view(), name='kpdmassignment-detail'),
    path('kpdm-assignment/<int:pk>/soft-delete/', kpdm_assignment_views.SoftDel.as_view(), name='kpdmassignment-soft-delete'),
    path('kpdm-assignment/<int:pk>/terminate/', kpdm_assignment_views.terminate, name='kpdmassignment-terminate'),
    path('kpdm-assignment/<int:pk>/change-status/', kpdm_assignment_views.change_status, name='kpdmassignment-change-status'),

    # KPDMValidation URLs (NKAM only)
    path('kpdm-validation/', kpdm_validation_views.List.as_view(), name='kpdmvalidation-list'),
    path('kpdm-validation/ajax/', kpdm_validation_views.Ajax.as_view(), name='kpdmvalidation-ajax'),
    path('kpdm-validation/<int:pk>/detail/', kpdm_validation_views.Detail.as_view(), name='kpdmvalidation-detail'),
    path('kpdm-validation/<int:pk>/approve/', kpdm_validation_views.approve, name='kpdmvalidation-approve'),
    path('kpdm-validation/<int:pk>/reject/', kpdm_validation_views.reject, name='kpdmvalidation-reject'),

    # KAMVisitPlan URLs
    path('kam-visit-plan/', kam_visit_plan_views.List.as_view(), name='kamvisitplan-list'),
    path('kam-visit-plan/ajax/', kam_visit_plan_views.Ajax.as_view(), name='kamvisitplan-ajax'),
    path('kam-visit-plan/add/', kam_visit_plan_views.plan_add, name='kamvisitplan-add'),
    path('kam-visit-plan/customers-for-contact/', kam_visit_plan_views.get_customers_for_contact, name='kamvisitplan-customers-for-contact'),
    path('kam-visit-plan/assignments-by-customers/', kam_visit_plan_views.get_assignments_by_customers, name='kamvisitplan-assignments-by-customers'),
    path('kam-visit-plan/visit-target-for-period/', kam_visit_plan_views.get_visit_target_for_period, name='kamvisitplan-visit-target-for-period'),
    path('kam-visit-plan/<int:pk>/edit/', kam_visit_plan_views.plan_edit, name='kamvisitplan-edit'),
    path('kam-visit-plan/<int:pk>/detail/', kam_visit_plan_views.Detail.as_view(), name='kamvisitplan-detail'),
    path('kam-visit-plan/<int:pk>/soft-delete/', kam_visit_plan_views.SoftDel.as_view(), name='kamvisitplan-soft-delete'),
    path('kam-visit-plan/<int:pk>/change-status/', kam_visit_plan_views.change_status, name='kamvisitplan-change-status'),

    # KAMActualVisit URLs
    path('kam-actual-visit/', kam_actual_visit_views.List.as_view(), name='kamactualvisit-list'),
    path('kam-actual-visit/review-summary/', kam_actual_visit_views.review_summary, name='kamactualvisit-review-summary'),
    path('kam-actual-visit/review-summary/<int:pk>/detail/', kam_actual_visit_views.review_detail, name='kamactualvisit-review-detail'),
    path('kam-actual-visit/ajax/', kam_actual_visit_views.Ajax.as_view(), name='kamactualvisit-ajax'),
    path('kam-actual-visit/add/', kam_actual_visit_views.actual_add, name='kamactualvisit-add'),
    path('kam-actual-visit/plan-items/', kam_actual_visit_views.get_plan_items, name='kamactualvisit-plan-items'),
    path('kam-actual-visit/location-detail/', kam_actual_visit_views.get_location_detail, name='kamactualvisit-location-detail'),
    path('kam-actual-visit/<int:pk>/edit/', kam_actual_visit_views.actual_edit, name='kamactualvisit-edit'),
    path('kam-actual-visit/<int:pk>/detail/', kam_actual_visit_views.Detail.as_view(), name='kamactualvisit-detail'),
    path('kam-actual-visit/<int:pk>/review/', kam_actual_visit_views.review, name='kamactualvisit-review'),
    path('kam-actual-visit/<int:pk>/review-finalize-nkam/', kam_actual_visit_views.review_finalize_nkam, name='kamactualvisit-review-finalize-nkam'),
    path('kam-actual-visit/item/<int:pk>/review-edit/', kam_actual_visit_views.review_item_edit, name='kamactualvisit-item-review-edit'),
    path('kam-actual-visit/<int:pk>/soft-delete/', kam_actual_visit_views.SoftDel.as_view(), name='kamactualvisit-soft-delete'),
    path('kam-actual-visit/<int:pk>/change-status/', kam_actual_visit_views.change_status, name='kamactualvisit-change-status'),

    # MarketCompany URLs
    path('market-company/', market_company_views.List.as_view(), name='marketcompany-list'),
    path('market-company/ajax/', market_company_views.Ajax.as_view(), name='marketcompany-ajax'),
    path('market-company/add/', market_company_views.Create.as_view(), name='marketcompany-add'),
    path('market-company/<int:pk>/edit/', market_company_views.Update.as_view(), name='marketcompany-edit'),
    path('market-company/<int:pk>/detail/', market_company_views.Detail.as_view(), name='marketcompany-detail'),
    path('market-company/<int:pk>/soft-delete/', market_company_views.SoftDel.as_view(), name='marketcompany-soft-delete'),
    path('market-company/<int:pk>/change-status/', market_company_views.change_status, name='marketcompany-change-status'),

    # MarketProduct URLs
    path('market-product/', market_product_views.List.as_view(), name='marketproduct-list'),
    path('market-product/ajax/', market_product_views.Ajax.as_view(), name='marketproduct-ajax'),
    path('market-product/add/', market_product_views.Create.as_view(), name='marketproduct-add'),
    path('market-product/<int:pk>/edit/', market_product_views.Update.as_view(), name='marketproduct-edit'),
    path('market-product/<int:pk>/detail/', market_product_views.Detail.as_view(), name='marketproduct-detail'),
    path('market-product/<int:pk>/soft-delete/', market_product_views.SoftDel.as_view(), name='marketproduct-soft-delete'),
    path('market-product/<int:pk>/change-status/', market_product_views.change_status, name='marketproduct-change-status'),
    path('iqvia-product-autocomplete/', autocomplete_view(IQV_Product).as_view(), name='iqvia-product-autocomplete'),
    path('base-product-autocomplete/', autocomplete_view(Product).as_view(), name='base-product-autocomplete'),
    path('base-company-autocomplete/', autocomplete_view(Company).as_view(), name='base-company-autocomplete'),
    path('iqvia-company-autocomplete/', autocomplete_view(IQV_Company).as_view(), name='iqvia-company-autocomplete'),
    path('market-product-autocomplete/', kpdm_competitor_views.MarketProductAutocomplete.as_view(), name='market-product-autocomplete'),
    
    path('dashboard/', include('apps.crm.urls.dashboard_urls')),
    path('person-autocomplete/', autocomplete_view(Person).as_view(), name='person-autocomplete'),
]