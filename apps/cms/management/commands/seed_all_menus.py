# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Seed All CMS Menus Command                          ║
# ║  Type: Command                                             ║
# ║  Purpose: In-place table synchronizer for ApplicationList, ║
# ║           ModuleList, and MenuItem in the CMS database.    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/cms/management/commands/seed_all_menus.py      ║
# ║  Created: 2026-10-19 by Antigravity                        ║
# ║  Updates: 2026-10-19 - In-place update of database tables, ║
# ║           deduplication, parent hierarchy, and permission  ║
# ║           preservation without HTML hardcoding.            ║
# ╚════════════════════════════════════════════════════════════╝
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q
from apps.cms.models.app_managers_models import ApplicationList
from apps.cms.models.module_managers_models import ModuleList
from apps.cms.models.menu_system_models import MenuItem
from apps.base.models.permission_models import CMSPermission, Role
from apps.base.context_processors import clear_has_access_cache


# ──────────────────────────────────────────────────────────────
# CANONICAL APPLICATION DEFINITIONS
# ──────────────────────────────────────────────────────────────
APPLICATIONS = [
    {"code": "SM", "name": "Sales Management", "shortname": "Sales", "initial": "SM", "icon": "fas fa-chart-line", "order": 1},
    {"code": "BO", "name": "Business Operation Management", "shortname": "BOM", "initial": "BO", "icon": "fas fa-boxes", "order": 2},
    {"code": "SC", "name": "Supply Chain Management", "shortname": "Supply Chain", "initial": "SCM", "icon": "fas fa-dolly-flatbed", "order": 3},
    {"code": "BI", "name": "Analytics & Market Intelligence", "shortname": "Analytics", "initial": "BI", "icon": "fas fa-chart-pie", "order": 4},
    {"code": "CR", "name": "Customer Relationship Management", "shortname": "CRM", "initial": "CRM", "icon": "fas fa-user-md", "order": 5},
    {"code": "FA", "name": "Finance & Accounting Management", "shortname": "Finance", "initial": "FA", "icon": "fas fa-balance-scale", "order": 6},
    {"code": "HC", "name": "Human Capital Development", "shortname": "Human Capital", "initial": "HC", "icon": "fas fa-users-cog", "order": 7},
    {"code": "RA", "name": "Regulatory Affair Management", "shortname": "Regulatory Affairs", "initial": "RA", "icon": "fas fa-certificate", "order": 8},
    {"code": "ADM", "name": "Administration", "shortname": "Administration", "initial": "ADM", "icon": "fas fa-cogs", "order": 9},
]

# ──────────────────────────────────────────────────────────────
# CANONICAL MODULE DEFINITIONS
# ──────────────────────────────────────────────────────────────
MODULES = [
    # Sales Management
    {"app_code": "SM", "code": "SM-SellOut", "name": "Selling Out Module", "shortname": "Selling Out", "initial": "SO", "icon": "fas fa-shopping-cart", "order": 1},
    {"app_code": "SM", "code": "SM-Territories", "name": "Territory Management Module", "shortname": "Territory", "initial": "TM", "icon": "fas fa-map-marked-alt", "order": 2},
    {"app_code": "SM", "code": "SM-Products", "name": "Products Module", "shortname": "Products", "initial": "PRD", "icon": "fas fa-pills", "order": 3},
    {"app_code": "SM", "code": "SM-Sales", "name": "Sales Data Module", "shortname": "Sales Data", "initial": "SD", "icon": "fas fa-database", "order": 4},
    {"app_code": "SM", "code": "SM-MD", "name": "Master Data Module", "shortname": "Master Data", "initial": "MD", "icon": "fas fa-server", "order": 5},

    # Business Operation Management
    {"app_code": "BO", "code": "BO-Dash", "name": "Business Operation Dashboard", "shortname": "Dashboards", "initial": "DSH", "icon": "fas fa-chart-pie", "order": 1},
    {"app_code": "BO", "code": "BO-SubDist", "name": "Customer Maintenance", "shortname": "Sub-Distributor", "initial": "SBD", "icon": "fas fa-user-friends", "order": 2},
    {"app_code": "BO", "code": "BO-Freight Cost", "name": "Freight Cost Module", "shortname": "Freight Cost", "initial": "FC", "icon": "fas fa-shipping-fast", "order": 3},
    {"app_code": "BO", "code": "BO-Warehouse", "name": "Warehouse Module", "shortname": "Warehouse", "initial": "WH", "icon": "fas fa-warehouse", "order": 4},
    {"app_code": "BO", "code": "BO-Stock", "name": "Stocks Module", "shortname": "Stocks", "initial": "STK", "icon": "fas fa-cubes", "order": 5},
    {"app_code": "BO", "code": "BO-BestEstimate", "name": "Best Estimate Module", "shortname": "Best Estimate", "initial": "BE", "icon": "fas fa-calculator", "order": 6},

    # Supply Chain Management
    {"app_code": "SC", "code": "SC-Dist", "name": "Distribution Module", "shortname": "Distribution", "initial": "DIS", "icon": "fas fa-truck-moving", "order": 1},
    {"app_code": "SC", "code": "SC-Mfg", "name": "Manufacturing Module", "shortname": "Manufacturing", "initial": "MFG", "icon": "fas fa-industry", "order": 2},

    # Analytics & Market Intelligence
    {"app_code": "BI", "code": "BI-IQVIA", "name": "IQVIA Analytics", "shortname": "IQVIA", "initial": "IQV", "icon": "fas fa-chart-bar", "order": 1},

    # Customer Relationship Management
    {"app_code": "CR", "code": "CR-HOSP", "name": "Hospital Module", "shortname": "Hospital", "initial": "HSP", "icon": "fas fa-hospital", "order": 1},
    {"app_code": "CR", "code": "CR-DOCT", "name": "Doctor Module", "shortname": "Doctor", "initial": "DOC", "icon": "fas fa-user-md", "order": 2},
    {"app_code": "CR", "code": "CR-KAM", "name": "Key Account Module", "shortname": "Key Account", "initial": "KAM", "icon": "fas fa-briefcase", "order": 3},
    {"app_code": "CR", "code": "CR-KPD", "name": "KPDM Master Data", "shortname": "Master Data", "initial": "KPD", "icon": "fas fa-folder", "order": 4},

    # Finance & Accounting Management
    {"app_code": "FA", "code": "FA-FADash", "name": "Finance Dashboard", "shortname": "Dashboard", "initial": "DSH", "icon": "fas fa-chart-line", "order": 1},
    {"app_code": "FA", "code": "FA-Price", "name": "Price Module", "shortname": "Price", "initial": "PRC", "icon": "fas fa-tags", "order": 2},

    # Human Capital Development
    {"app_code": "HC", "code": "HC-Dash", "name": "Human Capital Dashboard", "shortname": "Dashboard", "initial": "DSH", "icon": "fas fa-tachometer-alt", "order": 1},
    {"app_code": "HC", "code": "HC-HR", "name": "Human Resources", "shortname": "HR Core", "initial": "HR", "icon": "fas fa-user-tie", "order": 2},
    {"app_code": "HC", "code": "HC-ORG", "name": "Organization Module", "shortname": "Organization", "initial": "ORG", "icon": "fas fa-sitemap", "order": 3},
    {"app_code": "HC", "code": "HC-KPI", "name": "Performance & KPI", "shortname": "Performance", "initial": "KPI", "icon": "fas fa-bullseye", "order": 4},

    # Regulatory Affair Management
    {"app_code": "RA", "code": "RA-ML", "name": "Regulatory Affairs Master List", "shortname": "Master List", "initial": "ML", "icon": "fas fa-book-medical", "order": 1},

    # Administration
    {"app_code": "ADM", "code": "ADM-UAC", "name": "User Access", "shortname": "User Access", "initial": "UAC", "icon": "fas fa-users-cog", "order": 1},
    {"app_code": "ADM", "code": "ADM-SYS", "name": "System Tools", "shortname": "System Tools", "initial": "SYS", "icon": "fas fa-tools", "order": 2},
]

# ──────────────────────────────────────────────────────────────
# CANONICAL MENU ITEM DEFINITIONS
# ──────────────────────────────────────────────────────────────
MENU_ITEMS = [
    # ── SM: Sales Management ──────────────────────────────────
    # Selling Out (SM-SellOut)
    {"target_id": 2, "code": "SM-SO-DASH", "name": "Sales Dashboard", "shortname": "Sales Dash", "icon": "fas fa-tachometer-alt", "url": "/sales/bi/dashboard/sales", "app": "SM", "mod": "SM-SellOut", "order": 1},
    {"target_id": 5, "code": "SM-SO-ECAT", "name": "Ecatalog Dashboard", "shortname": "Ecatalog Dash", "icon": "fas fa-file-invoice", "url": "/sales/bi/dashboard/ecatalog", "app": "SM", "mod": "SM-SellOut", "order": 2},
    {"target_id": 50, "code": "SM-SO-RPT", "name": "Sellingout Reports", "shortname": "Reports", "icon": "fas fa-chart-bar", "url": "/sales/reports/selling-out", "app": "SM", "mod": "SM-SellOut", "order": 3},
    {"target_id": 129, "code": "SM-SO-TRX", "name": "Sellingout Transactions", "shortname": "Transactions", "icon": "fas fa-receipt", "url": "/sales/selling-out/transactions/", "app": "SM", "mod": "SM-SellOut", "order": 4},

    # Territory Management (SM-Territories)
    {"target_id": 15, "code": "SM-TM-REG", "name": "Region Province Matrix", "shortname": "Region Matrix", "icon": "fas fa-th-large", "url": "/sales/territory/region-matrix/", "app": "SM", "mod": "SM-Territories", "order": 1},
    {"target_id": 16, "code": "SM-TM-AREA", "name": "Area Regency Matrix", "shortname": "Area Matrix", "icon": "fas fa-th", "url": "/sales/territory/area-matrix/", "app": "SM", "mod": "SM-Territories", "order": 2},
    {"target_id": 51, "code": "SM-TM-ASSIGN", "name": "Territory Assignment", "shortname": "Assignment", "icon": "fas fa-user-check", "url": "/sales/territory/territory-assignment/", "app": "SM", "mod": "SM-Territories", "order": 3},
    {"target_id": 63, "code": "SM-TM-COV", "name": "Coverage Overview", "shortname": "Coverage", "icon": "fas fa-globe-asia", "url": "/sales/territory/coverage-overview/", "app": "SM", "mod": "SM-Territories", "order": 4},
    {"target_id": 74, "code": "SM-TM-MAP", "name": "Outlet Mapping", "shortname": "Outlet Mapping", "icon": "fas fa-user-tag", "url": "/sales/territory/missing-customers/", "app": "SM", "mod": "SM-Territories", "order": 5},

    # Products (SM-Products)
    {"target_id": 28, "code": "SM-PRD-LIST", "name": "Product List", "shortname": "Products", "icon": "fas fa-boxes", "url": "/sales/product-module/product/", "app": "SM", "mod": "SM-Products", "order": 1},

    # Sales Data (SM-Sales)
    {"target_id": 25, "code": "SM-SD-STOCK", "name": "Stock Daily Distributor", "shortname": "Stock Daily", "icon": "fas fa-calendar-day", "url": "/sales/sales-module/stock-daily-distributor/", "app": "SM", "mod": "SM-Sales", "order": 1},
    {"target_id": 26, "code": "SM-SD-MUP", "name": "Raw MUP-SO", "shortname": "Raw MUP-SO", "icon": "fas fa-file-alt", "url": "/sales/sales-module/raw-mu-so/", "app": "SM", "mod": "SM-Sales", "order": 2},
    {"target_id": 27, "code": "SM-SD-APL", "name": "Raw APL-SO", "shortname": "Raw APL-SO", "icon": "fas fa-file-alt", "url": "/sales/sales-module/raw-apl-so/", "app": "SM", "mod": "SM-Sales", "order": 3},
    {"target_id": 104, "code": "SM-SD-APP", "name": "Raw APP-SO", "shortname": "Raw APP-SO", "icon": "fas fa-file-alt", "url": "/sales/sales-module/raw-app-so/", "app": "SM", "mod": "SM-Sales", "order": 4},

    # Master Data (SM-MD)
    {"target_id": 8, "code": "SM-MD-OUTLET", "name": "Outlets", "shortname": "Outlets", "icon": "fas fa-store-alt", "url": "/sales/outlets/", "app": "SM", "mod": "SM-MD", "order": 1},
    {"target_id": 139, "code": "SM-MD-DIST", "name": "Distributors", "shortname": "Distributors", "icon": "fas fa-truck", "url": "/sales/distributors/", "app": "SM", "mod": "SM-MD", "order": 2},

    # ── BO: Business Operation Management ──────────────────────
    # Dashboards (BO-Dash)
    {"target_id": 3, "code": "BO-DSH-DIST", "name": "Distribution Dashboard", "shortname": "Distribution Dash", "icon": "fas fa-tachometer-alt", "url": "/bom/bi/dashboard/distribution/", "app": "BO", "mod": "BO-Dash", "order": 1},
    {"target_id": 4, "code": "BO-DSH-STK", "name": "Stock Dashboard", "shortname": "Stock Dash", "icon": "fas fa-layer-group", "url": "/bom/bi/dashboard/stock/", "app": "BO", "mod": "BO-Dash", "order": 2},

    # Sub-Distributor (BO-SubDist)
    {"target_id": 23, "code": "BO-SD-LIST", "name": "Sub-Distributor Maintenance", "shortname": "Sub-Distributors", "icon": "fas fa-user-friends", "url": "/bom/customer-maintenance/sub-distributor/", "app": "BO", "mod": "BO-SubDist", "order": 1},
    {"target_id": 53, "code": "BO-SD-DASH", "name": "Sub-Distributor Dashboard", "shortname": "Sub-Dist Dash", "icon": "fas fa-chart-line", "url": "/bom/customer-maintenance/sub-distributor/dashboard/", "app": "BO", "mod": "BO-SubDist", "order": 2},

    # Freight Cost (BO-Freight Cost)
    {"target_id": 59, "code": "BO-FC-LIST", "name": "Freight Cost List", "shortname": "Freight Cost", "icon": "fas fa-file-invoice-dollar", "url": "/bom/freight-cost/freightcost/", "app": "BO", "mod": "BO-Freight Cost", "order": 1},
    {"target_id": 58, "code": "BO-FC-DASH", "name": "Freight Cost Dashboard", "shortname": "FC Dashboard", "icon": "fas fa-chart-bar", "url": "/bom/freight-cost/freightcost/dashboard/", "app": "BO", "mod": "BO-Freight Cost", "order": 2},

    # Warehouse (BO-Warehouse)
    {"target_id": 29, "code": "BO-WH-PAL", "name": "Warehouse Palettes", "shortname": "Palettes", "icon": "fas fa-pallet", "url": "/bom/warehouse-palettes/", "app": "BO", "mod": "BO-Warehouse", "order": 1},

    # Stocks (BO-Stock)
    {"target_id": 105, "code": "BO-STK-BRN", "name": "Branch Stock", "shortname": "Branch Stock", "icon": "fas fa-store", "url": "/bom/stock/branch-stock/", "app": "BO", "mod": "BO-Stock", "order": 1},
    {"target_id": 30, "code": "BO-STK-USER", "name": "Branch Stock Summary", "shortname": "Stock Summary", "icon": "fas fa-clipboard-list", "url": "/bom/branchstocksummary/user/", "app": "BO", "mod": "BO-Stock", "order": 2},
    {"target_id": 55, "code": "BO-STK-DASH", "name": "Branch Stock Summary Dashboard", "shortname": "Summary Dash", "icon": "fas fa-chart-pie", "url": "/bom/branchstocksummary/dashboard/", "app": "BO", "mod": "BO-Stock", "order": 3},

    # Best Estimate (BO-BestEstimate)
    {"target_id": 61, "code": "BO-BE-MAIN", "name": "Best Estimate", "shortname": "Best Estimate", "icon": "fas fa-calculator", "url": "/bom/best-estimate/", "app": "BO", "mod": "BO-BestEstimate", "order": 1},
    {"target_id": 70, "code": "BO-BE-RM", "name": "Best Estimate RM Review", "shortname": "RM Review", "icon": "fas fa-clipboard-check", "url": "/bom/best-estimate/rm-view/", "app": "BO", "mod": "BO-BestEstimate", "order": 2},

    # ── SC: Supply Chain Management ────────────────────────────
    # Distribution (SC-Dist)
    {"target_id": 1, "code": "SC-DIS-ORD", "name": "Distributor Orders", "shortname": "Dist Orders", "icon": "fas fa-clipboard-list", "url": "/supplychain/orders/", "app": "SC", "mod": "SC-Dist", "order": 1},
    {"target_id": 31, "code": "SC-DIS-BRN", "name": "Branches", "shortname": "Branches", "icon": "fas fa-code-branch", "url": "/supplychain/distribution/branches/", "app": "SC", "mod": "SC-Dist", "order": 2},
    {"target_id": 71, "code": "SC-DIS-PO", "name": "Purchase Orders", "shortname": "Purchase Orders", "icon": "fas fa-file-invoice-dollar", "url": "/supplychain/purchase-orders/", "app": "SC", "mod": "SC-Dist", "order": 3},
    {"target_id": 19, "code": "SC-DIS-DPO", "name": "Distributor Order Monitor", "shortname": "Order Monitor", "icon": "fas fa-desktop", "url": "/supplychain/bi/dashboard/distpo/", "app": "SC", "mod": "SC-Dist", "order": 4},
    {"target_id": 18, "code": "SC-DIS-FDO", "name": "Factory Delivery Monitor", "shortname": "Delivery Monitor", "icon": "fas fa-industry", "url": "/supplychain/bi/dashboard/facdo/", "app": "SC", "mod": "SC-Dist", "order": 5},
    {"target_id": 17, "code": "SC-DIS-MSTK", "name": "MUP Stock Dashboard", "shortname": "MUP Stock", "icon": "fas fa-chart-pie", "url": "/supplychain/bi/dashboard/mupstock/", "app": "SC", "mod": "SC-Dist", "order": 6},
    {"target_id": 20, "code": "SC-DIS-FSTK", "name": "Factory Stock Monitor", "shortname": "Factory Stock", "icon": "fas fa-poll", "url": "/supplychain/bi/dashboard/facstock/", "app": "SC", "mod": "SC-Dist", "order": 7},

    # Manufacturing (SC-Mfg)
    {"target_id": 77, "code": "SC-QSD", "name": "Sales & Distribution", "shortname": "QAD S&D", "icon": "fas fa-truck-loading", "url": None, "app": "SC", "mod": "SC-Mfg", "order": 1},
    {"target_id": 78, "code": "SC-MFG-SO", "name": "QAD Sales Orders", "shortname": "Sales Orders", "icon": "fas fa-shopping-basket", "url": "/supplychain/manufacturing/qad/sales-orders/", "app": "SC", "mod": "SC-Mfg", "parent_code": "SC-QSD", "order": 1},
    {"target_id": 79, "code": "SC-MFG-DO", "name": "QAD Delivery Orders", "shortname": "Delivery Orders", "icon": "fas fa-truck-loading", "url": "/supplychain/manufacturing/qad/delivery-orders/", "app": "SC", "mod": "SC-Mfg", "parent_code": "SC-QSD", "order": 2},
    {"target_id": 80, "code": "SC-MFG-INV", "name": "QAD Invoices", "shortname": "Invoices", "icon": "fas fa-file-invoice", "url": "/supplychain/manufacturing/qad/invoices/", "app": "SC", "mod": "SC-Mfg", "parent_code": "SC-QSD", "order": 3},
    {"target_id": 81, "code": "SC-MFG-WO", "name": "QAD Work Orders", "shortname": "Work Orders", "icon": "fas fa-tools", "url": "/supplychain/manufacturing/qad/work-orders/", "app": "SC", "mod": "SC-Mfg", "parent_code": "SC-QSD", "order": 4},
    {"target_id": 151, "code": "SC-MFG-SYNC", "name": "SCM sync monitor", "shortname": "SCM Sync Monitor", "icon": "fas fa-sync-alt", "url": "/supplychain/manufacturing/qad-sync/", "app": "SC", "mod": "SC-Mfg", "order": 2},

    # ── BI: Analytics & Market Intelligence ───────────────────
    {"target_id": 47, "code": "BI-IQV-TRN", "name": "IQVIA Trendline", "shortname": "Trendline", "icon": "fas fa-chart-line", "url": "/analytics/iqvia/trendline", "app": "BI", "mod": "BI-IQVIA", "order": 1},
    {"target_id": 48, "code": "BI-IQV-MSH", "name": "IQVIA Market Share", "shortname": "Market Share", "icon": "fas fa-chart-pie", "url": "/analytics/iqvia/market-share", "app": "BI", "mod": "BI-IQVIA", "order": 2},
    {"target_id": 49, "code": "BI-IQV-GRO", "name": "IQVIA Growth", "shortname": "Growth", "icon": "fas fa-chart-bar", "url": "/analytics/iqvia/growth", "app": "BI", "mod": "BI-IQVIA", "order": 3},
    {"target_id": 52, "code": "BI-IQV-IMP", "name": "IQVIA Data Import", "shortname": "Data Import", "icon": "fas fa-cloud-upload-alt", "url": "/analytics/iqvia/import-menu", "app": "BI", "mod": "BI-IQVIA", "order": 4},

    # ── CR: Customer Relationship Management ──────────────────
    # Hospital (CR-HOSP)
    {"target_id": 42, "code": "CR-HSP-LST", "name": "Hospital List", "shortname": "Hospital List", "icon": "fas fa-hospital", "url": "/crm/dashboard/hospital/", "app": "CR", "mod": "CR-HOSP", "order": 1},
    {"target_id": 21, "code": "CR-HSP-DSH", "name": "Hospital Profile Dashboard", "shortname": "Hospital Dash", "icon": "fas fa-chart-line", "url": "/crm/bi/dashboard/hospital/", "app": "CR", "mod": "CR-HOSP", "order": 2},

    # Doctor (CR-DOCT)
    {"target_id": 43, "code": "CR-DOC-LST", "name": "Doctor List", "shortname": "Doctor List", "icon": "fas fa-user-md", "url": "/crm/dashboard/hcp/", "app": "CR", "mod": "CR-DOCT", "order": 1},
    {"target_id": 46, "code": "CR-DOC-ANL", "name": "Doctor Analytics Dashboard", "shortname": "Analytics Dash", "icon": "fas fa-chart-area", "url": "/crm/dashboard/analytics/", "app": "CR", "mod": "CR-DOCT", "order": 2},

    # Key Account (CR-KAM)
    {"target_id": 6, "code": "CR-KAM-DSH", "name": "KAM Activity Dashboard", "shortname": "KAM Dash", "icon": "fas fa-chart-pie", "url": "/crm/bi/dashboard/kamactivity/", "app": "CR", "mod": "CR-KAM", "order": 1},
    {"target_id": 154, "code": "CR-KAM-PLN", "name": "KAM Visit Plan", "shortname": "Visit Plan", "icon": "fas fa-calendar-alt", "url": "/crm/kam-visit-plan/", "app": "CR", "mod": "CR-KAM", "order": 2},
    {"target_id": 155, "code": "CR-KAM-ACT", "name": "KAM Actual Visit", "shortname": "Actual Visit", "icon": "fas fa-walking", "url": "/crm/kam-actual-visit/", "app": "CR", "mod": "CR-KAM", "order": 3},
    {"target_id": 156, "code": "CR-KAM-TRG", "name": "Visit Target", "shortname": "Visit Target", "icon": "fas fa-crosshairs", "url": "/crm/kpdm-visit-target/", "app": "CR", "mod": "CR-KAM", "order": 4},

    # KPDM Master Data (CR-KPD)
    {"target_id": 157, "code": "CR-KPD-DEP", "name": "Department", "shortname": "Department", "icon": "fas fa-building", "url": "/crm/kpdm-department/", "app": "CR", "mod": "CR-KPD", "order": 1},
    {"target_id": 158, "code": "CR-KPD-CMP", "name": "Competitor", "shortname": "Competitor", "icon": "fas fa-chess-knight", "url": "/crm/kpdm-competitor/", "app": "CR", "mod": "CR-KPD", "order": 2},
    {"target_id": 159, "code": "CR-KPD-PRG", "name": "Program", "shortname": "Program", "icon": "fas fa-tasks", "url": "/crm/kpdm-program/", "app": "CR", "mod": "CR-KPD", "order": 3},
    {"target_id": 160, "code": "CR-KPD-CMPY", "name": "Market Company", "shortname": "Company", "icon": "fas fa-industry", "url": "/crm/market-company/", "app": "CR", "mod": "CR-KPD", "order": 4},
    {"target_id": 161, "code": "CR-KPD-PRD", "name": "Market Product", "shortname": "Product", "icon": "fas fa-pills", "url": "/crm/market-product/", "app": "CR", "mod": "CR-KPD", "order": 5},

    # ── FA: Finance & Accounting Management ────────────────────
    {"target_id": 14, "code": "FA-DSH-AR", "name": "AR Balance Dashboard", "shortname": "AR Balance", "icon": "fas fa-money-bill-wave", "url": "/finance/bi/dashboard/arbalance/", "app": "FA", "mod": "FA-FADash", "order": 1},
    {"target_id": 60, "code": "FA-PRC-ITM", "name": "Item Price", "shortname": "Item Price", "icon": "fas fa-tags", "url": "/finance/price-module/itemprice/", "app": "FA", "mod": "FA-Price", "order": 1},

    # ── HC: Human Capital Development ──────────────────────────
    # Dashboard (HC-Dash)
    {"target_id": 24, "code": "HC-DSH-DEMO", "name": "HCD Demography", "shortname": "Demography", "icon": "fas fa-users", "url": "/cms/dashboard_views/?menu=HCDDemograph", "app": "HC", "mod": "HC-Dash", "order": 1},
    {"target_id": 32, "code": "HC-DSH-MRDP", "name": "HCD MRDP", "shortname": "MRDP", "icon": "fas fa-chart-line", "url": "/cms/dashboard_views/?menu=HCDMRDP", "app": "HC", "mod": "HC-Dash", "order": 2},

    # HR Core (HC-HR)
    {"target_id": 9, "code": "HC-HR-EMP", "name": "Employees", "shortname": "Employees", "icon": "fas fa-id-badge", "url": "/humancapital/employee/", "app": "HC", "mod": "HC-HR", "order": 1},

    # Organization (HC-ORG)
    {"target_id": 41, "code": "HC-ORG-OGM", "name": "Organogram", "shortname": "Organogram", "icon": "fas fa-project-diagram", "url": "/humancapital/organogram/", "app": "HC", "mod": "HC-ORG", "order": 1},
    {"target_id": 76, "code": "HC-ORG-ORGM", "name": "Organization Management Console", "shortname": "Org Management", "icon": "fas fa-network-wired", "url": "/humancapital/orgm/", "app": "HC", "mod": "HC-ORG", "order": 2},
    {"target_id": 10, "code": "HC-ORG-LIST", "name": "Organizations", "shortname": "Organizations", "icon": "fas fa-building", "url": "/humancapital/organization/", "app": "HC", "mod": "HC-ORG", "order": 3},
    {"target_id": 11, "code": "HC-ORG-POS", "name": "Positions", "shortname": "Positions", "icon": "fas fa-chair", "url": "/humancapital/position/", "app": "HC", "mod": "HC-ORG", "order": 4},
    {"target_id": 12, "code": "HC-ORG-ASG", "name": "Employee Assignment", "shortname": "Assignment", "icon": "fas fa-user-tag", "url": "/humancapital/assignment/", "app": "HC", "mod": "HC-ORG", "order": 5},

    # Performance & KPI (HC-KPI)
    {"target_id": 36, "code": "kpi-menu", "name": "KPI", "shortname": "KPI", "icon": "fas fa-trophy", "url": "#", "app": "HC", "mod": "HC-KPI", "order": 1},
    {"target_id": 35, "code": "HC-KPI-HOME", "name": "KPI Home", "shortname": "KPI Home", "icon": "fas fa-home", "url": "/performance/kpi/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 1},
    {"target_id": 66, "code": "HC-KPI-MY", "name": "My KPI", "shortname": "My KPI", "icon": "fas fa-user-check", "url": "/performance/kpi/my/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 2},
    {"target_id": 38, "code": "HC-KPI-PRD", "name": "All Periods", "shortname": "Periods", "icon": "fas fa-calendar-alt", "url": "/performance/kpi/periods/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 3},
    {"target_id": 40, "code": "HC-KPI-MOD", "name": "Performance Models", "shortname": "Models", "icon": "fas fa-sliders-h", "url": "/performance/kpi/models/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 4},
    {"target_id": 39, "code": "HC-KPI-GRP", "name": "Performance Groups", "shortname": "Groups", "icon": "fas fa-layer-group", "url": "/performance/kpi/groups/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 5},
    {"target_id": 64, "code": "HC-KPI-SRC", "name": "Data Sources", "shortname": "Data Sources", "icon": "fas fa-database", "url": "/performance/kpi/data-sources/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 6},
    {"target_id": 65, "code": "HC-KPI-GOL", "name": "Performance Goals", "shortname": "Goals", "icon": "fas fa-flag-checkered", "url": "/performance/kpi/goals/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 7},
    {"target_id": 67, "code": "HC-KPI-LVL", "name": "KPI Levels", "shortname": "Levels", "icon": "fas fa-signal", "url": "/performance/kpi/kpi-levels/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 8},
    {"target_id": 68, "code": "HC-KPI-MAP", "name": "Level Mapping", "shortname": "Mapping", "icon": "fas fa-map", "url": "/performance/kpi/level-mapping/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 9},
    {"target_id": 69, "code": "HC-KPI-WGT", "name": "PA Overall Weights", "shortname": "Weights", "icon": "fas fa-weight-hanging", "url": "/performance/kpi/pa-weights/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 10},
    {"target_id": 34, "code": "HC-KPI-IMP", "name": "KPI Import", "shortname": "Import", "icon": "fas fa-file-import", "url": "/performance/kpi/import/", "app": "HC", "mod": "HC-KPI", "parent_code": "kpi-menu", "order": 11},

    # ── RA: Regulatory Affair Management ───────────────────────
    # Top-level entities
    {"target_id": 82, "code": "RA-ML-PM", "name": "Product Master", "shortname": "Product Master", "icon": "fas fa-file-alt", "url": "/regulatory/product-masters/", "app": "RA", "mod": "RA-ML", "order": 1},
    {"target_id": 83, "code": "RA-ML-PRD", "name": "Products", "shortname": "Products", "icon": "fas fa-pills", "url": "/regulatory/products/", "app": "RA", "mod": "RA-ML", "order": 2},
    {"target_id": 84, "code": "RA-ML-BRD", "name": "Product Brands", "shortname": "Brands", "icon": "fas fa-tag", "url": "/regulatory/brands/", "app": "RA", "mod": "RA-ML", "order": 3},
    {"target_id": 85, "code": "RA-ML-REG", "name": "Registrations", "shortname": "Registrations", "icon": "fas fa-id-card", "url": "/regulatory/registrations/", "app": "RA", "mod": "RA-ML", "order": 4},
    {"target_id": 86, "code": "RA-ML-DSB", "name": "Drug Substances", "shortname": "Drug Substances", "icon": "fas fa-capsules", "url": "/regulatory/drug-substances/", "app": "RA", "mod": "RA-ML", "order": 5},
    {"target_id": 87, "code": "RA-ML-SUP", "name": "Suppliers", "shortname": "Suppliers", "icon": "fas fa-truck", "url": "/regulatory/suppliers/", "app": "RA", "mod": "RA-ML", "order": 6},

    # Submenu Header: Manufacturers & Sites (RA110)
    {"target_id": 88, "code": "RA110", "name": "Manufacturers & Sites", "shortname": "Mfg & Sites", "icon": "fas fa-industry", "url": "#", "app": "RA", "mod": "RA-ML", "order": 7},
    {"target_id": 89, "code": "RA-ML-MNF", "name": "Manufacturers", "shortname": "Manufacturers", "icon": "fas fa-building", "url": "/regulatory/manufacturers/", "app": "RA", "mod": "RA-ML", "parent_code": "RA110", "order": 1},
    {"target_id": 90, "code": "RA-ML-STE", "name": "Manufacturing Sites", "shortname": "Sites", "icon": "fas fa-map-marker-alt", "url": "/regulatory/sites/", "app": "RA", "mod": "RA-ML", "parent_code": "RA110", "order": 2},
    {"target_id": 91, "code": "RA-ML-MAH", "name": "MA Holders", "shortname": "MA Holders", "icon": "fas fa-user-shield", "url": "/regulatory/ma-holders/", "app": "RA", "mod": "RA-ML", "parent_code": "RA110", "order": 3},

    # Submenu Header: Master Data & Lookups (RA120)
    {"target_id": 92, "code": "RA120", "name": "Master Data & Lookups", "shortname": "Lookups", "icon": "fas fa-database", "url": "#", "app": "RA", "mod": "RA-ML", "order": 8},
    {"target_id": 93, "code": "RA-ML-DFM", "name": "Dosage Forms", "shortname": "Dosage Forms", "icon": "fas fa-tablets", "url": "/regulatory/dosage-forms/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 1},
    {"target_id": 94, "code": "RA-ML-TYP", "name": "Product Types", "shortname": "Product Types", "icon": "fas fa-filter", "url": "/regulatory/product-types/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 2},
    {"target_id": 95, "code": "RA-ML-ROA", "name": "Routes of Admin", "shortname": "Routes", "icon": "fas fa-route", "url": "/regulatory/routes/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 3},
    {"target_id": 96, "code": "RA-ML-STR", "name": "Strengths", "shortname": "Strengths", "icon": "fas fa-weight", "url": "/regulatory/strengths/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 4},
    {"target_id": 97, "code": "RA-ML-PCK", "name": "Pack Sizes", "shortname": "Pack Sizes", "icon": "fas fa-box-open", "url": "/regulatory/pack-sizes/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 5},
    {"target_id": 98, "code": "RA-ML-SHL", "name": "Shelf Lives", "shortname": "Shelf Lives", "icon": "fas fa-hourglass-half", "url": "/regulatory/shelf-lives/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 6},
    {"target_id": 99, "code": "RA-ML-STC", "name": "Storage Conditions", "shortname": "Storage", "icon": "fas fa-thermometer-half", "url": "/regulatory/storage-conditions/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 7},
    {"target_id": 100, "code": "RA-ML-SUB", "name": "Substances", "shortname": "Substances", "icon": "fas fa-atom", "url": "/regulatory/substances/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 8},
    {"target_id": 101, "code": "RA-ML-RGS", "name": "Regulatory Statuses", "shortname": "Reg Statuses", "icon": "fas fa-check-circle", "url": "/regulatory/regulatory-statuses/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 9},
    {"target_id": 102, "code": "RA-ML-CMS", "name": "Commercial Statuses", "shortname": "Comm Statuses", "icon": "fas fa-chart-line", "url": "/regulatory/commercial-statuses/", "app": "RA", "mod": "RA-ML", "parent_code": "RA120", "order": 10},

    # ── ADM: Administration ────────────────────────────────────
    # User Access (ADM-UAC)
    {"target_id": 75, "code": "ADM-UAC-USR", "name": "Users Console", "shortname": "Users", "icon": "fas fa-users", "url": "/base/users/", "app": "ADM", "mod": "ADM-UAC", "order": 1},
    {"target_id": 168, "code": "ADM-UAC-ROL", "name": "Roles Console", "shortname": "Roles", "icon": "fas fa-user-shield", "url": "/base/roles/", "app": "ADM", "mod": "ADM-UAC", "order": 2},
    {"target_id": 169, "code": "ADM-UAC-GRP", "name": "Groups Console", "shortname": "Groups", "icon": "fas fa-layer-group", "url": "/base/groups/", "app": "ADM", "mod": "ADM-UAC", "order": 3},
    {"target_id": 170, "code": "ADM-UAC-MAT", "name": "Access Matrix", "shortname": "Matrix", "icon": "fas fa-table", "url": "/base/access/", "app": "ADM", "mod": "ADM-UAC", "order": 4},

    # System Tools (ADM-SYS)
    {"target_id": 171, "code": "ADM-SYS-TRN", "name": "Translations Console", "shortname": "Translations", "icon": "fas fa-language", "url": "/base/translations/", "app": "ADM", "mod": "ADM-SYS", "order": 1},
    {"target_id": 172, "code": "ADM-SYS-VER", "name": "Version History", "shortname": "Version History", "icon": "fas fa-code-branch", "url": "/base/version-history/", "app": "ADM", "mod": "ADM-SYS", "order": 2},
    {"target_id": 103, "code": "ADM-SYS-ADM", "name": "Django Admin", "shortname": "Django Admin", "icon": "fas fa-toolbox", "url": "/admin/", "app": "ADM", "mod": "ADM-SYS", "order": 3},
]


# Redundant duplicate IDs created during previous runs to be safely deactivated (soft-deleted)
# Their permissions and canonical URLs have been transferred into the canonical records above
REDUNDANT_DUPLICATE_IDS = [
    130, 131, 132, 133, 134, 135, 136, 137, 138,
    140, 141, 142, 144, 145, 146, 147, 148, 149, 150,
    152, 153, 162, 163, 164, 165, 166, 167, 44, 177,
]


class Command(BaseCommand):
    help = "In-place table synchronizer for ApplicationList, ModuleList, and MenuItem in the CMS database"

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING("=== Updating CMS Navigation Tables In-Place ==="))

        with transaction.atomic():
            # 1. Synchronize Applications in ApplicationList table
            app_map = {}
            for app_data in APPLICATIONS:
                app_obj = ApplicationList.objects.filter(code=app_data["code"]).first()
                if not app_obj:
                    app_obj = ApplicationList.objects.create(
                        code=app_data["code"],
                        name=app_data["name"],
                        shortname=app_data["shortname"],
                        initial=app_data["initial"],
                        icon=app_data["icon"],
                        order=app_data["order"],
                        status=1,
                        deleted=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f"[+] Created App: {app_obj.name} ({app_obj.code})"))
                else:
                    app_obj.name = app_data["name"]
                    app_obj.shortname = app_data["shortname"]
                    app_obj.initial = app_data["initial"]
                    app_obj.icon = app_data["icon"]
                    app_obj.order = app_data["order"]
                    app_obj.status = 1
                    app_obj.deleted = False
                    app_obj.save()
                    self.stdout.write(f"[=] Updated App: {app_obj.name} ({app_obj.code})")

                app_map[app_data["code"]] = app_obj

            # Deactivate obsolete/duplicate applications
            ApplicationList.objects.filter(id__in=[1, 4, 15]).update(status=0)

            # 2. Synchronize Modules in ModuleList table
            mod_map = {}
            for mod_data in MODULES:
                app_obj = app_map[mod_data["app_code"]]
                mod_obj = ModuleList.objects.filter(code=mod_data["code"]).first()
                if not mod_obj:
                    mod_obj = ModuleList.objects.create(
                        code=mod_data["code"],
                        name=mod_data["name"],
                        shortname=mod_data["shortname"],
                        initial=mod_data["initial"],
                        icon=mod_data["icon"],
                        application=app_obj,
                        order=mod_data["order"],
                        status=1,
                        deleted=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f"   [+] Created Mod: {mod_obj.name} ({mod_obj.code})"))
                else:
                    mod_obj.name = mod_data["name"]
                    mod_obj.shortname = mod_data["shortname"]
                    mod_obj.initial = mod_data["initial"]
                    mod_obj.icon = mod_data["icon"]
                    mod_obj.application = app_obj
                    mod_obj.order = mod_data["order"]
                    mod_obj.status = 1
                    mod_obj.deleted = False
                    mod_obj.save()
                    self.stdout.write(f"   [=] Updated Mod: {mod_obj.name} ({mod_obj.code})")

                # Deactivate any duplicate module rows with the same code
                ModuleList.objects.filter(code=mod_data["code"]).exclude(id=mod_obj.id).update(status=0, deleted=True)

                mod_map[mod_data["code"]] = mod_obj

            # Deactivate obsolete/duplicate modules:
            ModuleList.objects.filter(id__in=[
                3, 4, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22,
                28, 30, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 46, 47, 48, 49, 50, 51
            ]).update(status=0, deleted=True)

            # 3. Synchronize MenuItems in MenuItem table in-place
            menu_by_code = {}
            parent_rel_queue = []

            for m_data in MENU_ITEMS:
                app_obj = app_map[m_data["app"]]
                mod_obj = mod_map[m_data["mod"]]

                target_id = m_data.get("target_id")
                menu_obj = None

                if target_id:
                    menu_obj = MenuItem.objects.filter(id=target_id).first()

                if not menu_obj:
                    menu_obj = MenuItem.objects.filter(code=m_data["code"]).first()

                if not menu_obj and m_data.get("url"):
                    menu_obj = MenuItem.objects.filter(url=m_data["url"]).first()

                if not menu_obj:
                    menu_obj = MenuItem.objects.create(
                        code=m_data["code"],
                        name=m_data["name"],
                        shortname=m_data["shortname"],
                        initial=m_data["code"][-3:],
                        application=app_obj,
                        module=mod_obj,
                        icon=m_data["icon"],
                        url=m_data["url"],
                        order=m_data["order"],
                        status=1,
                        deleted=False,
                    )
                    self.stdout.write(self.style.SUCCESS(f"      [+] Created Menu: {menu_obj.name} ({menu_obj.code})"))
                else:
                    menu_obj.code = m_data["code"]
                    menu_obj.name = m_data["name"]
                    menu_obj.shortname = m_data["shortname"]
                    menu_obj.initial = m_data["code"][-3:]
                    menu_obj.application = app_obj
                    menu_obj.module = mod_obj
                    menu_obj.icon = m_data["icon"]
                    menu_obj.url = m_data["url"]
                    menu_obj.order = m_data["order"]
                    menu_obj.status = 1
                    menu_obj.deleted = False
                    menu_obj.save()
                    self.stdout.write(f"      [=] Updated Menu: ID {menu_obj.id:3d} | {menu_obj.name} ({menu_obj.code})")

                menu_by_code[m_data["code"]] = menu_obj

                if m_data.get("parent_code"):
                    parent_rel_queue.append((menu_obj, m_data["parent_code"]))

            # Link parent menus for hierarchical rendering
            for child_menu, parent_code in parent_rel_queue:
                parent_menu = menu_by_code.get(parent_code) or MenuItem.objects.filter(code=parent_code).first()
                if parent_menu:
                    child_menu.parent = parent_menu
                    child_menu.save()
                    self.stdout.write(f"         └── Linked parent {parent_code} for {child_menu.code}")

            # 4. Deactivate redundant duplicate menu records (Soft Delete)
            deactivated = MenuItem.objects.filter(id__in=REDUNDANT_DUPLICATE_IDS).update(status=0, deleted=True)
            self.stdout.write(self.style.WARNING(f"\n[!] Safely deactivated {deactivated} redundant duplicate menu records."))

            # 5. Ensure System Administrator role has universal access to all active menus
            sysadmin_role = Role.objects.filter(name="System Administrator").first()
            if sysadmin_role:
                admin_perms = CMSPermission.objects.filter(role=sysadmin_role)
                active_menus = MenuItem.objects.filter(status=1, deleted=False)
                for perm in admin_perms:
                    perm.menu.add(*active_menus)
                self.stdout.write(self.style.SUCCESS(f"[+] Synced {active_menus.count()} active menus to System Administrator role."))

        # Clear access cache so all users see updated menu immediately
        clear_has_access_cache()
        self.stdout.write(self.style.SUCCESS("\n[✓] CMS Navigation Tables updated and cache cleared successfully!\n"))
