from decimal import Decimal
from io import BytesIO

import pandas as pd
from openpyxl import load_workbook
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.base.models.system_log_models import LogAction, SystemLog
from apps.base.models.translation_models import TranslationKey, TranslationModule
from apps.base.user_models import ForcePasswordStatus
from apps.bom.calculators.best_estimate_calculator import BestEstimateCalculator
from apps.bom.models import FreightCost, FreightCostDetail
from apps.bom.views.cycle_targets_views import CycleTargetImportView, CycleTargetTemplateDownloadView
from apps.cms.models.menu_system_models import MenuItem
from apps.humancapital.models import Position
from apps.sales.models import CycleTarget, Product, ProductGroup, ProductSubgroup
from apps.supplychain.models.distributions_models import BranchStock, Branch

User = get_user_model()


@override_settings(SYSTEM_LOG_SYNC=True)
class BOMViewTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(username="bomuser", password="bompassword")
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

    def test_dashboard_views_redirect_when_not_logged_in(self):
        views = [
            'bom:dash_distribution',
            'bom:dash_stock',
            'bom:branchstock_summary_dashboard',
            'bom:branchstock_summary_user',
        ]
        for view in views:
            response = self.client.get(reverse(view))
            self.assertEqual(response.status_code, 302)

    def test_dashboard_views_accessible_when_logged_in(self):
        self.client.force_login(self.user)
        views = [
            ('bom:dash_distribution', 'Distribution Dashboard'),
            ('bom:dash_stock', 'Stock Dashboard'),
            ('bom:branchstock_summary_dashboard', 'Branch Stock Summary Dashboard'),
            ('bom:branchstock_summary_user', 'Branch Stock Summary User Report'),
            ('bom:freight_cost_dashboard', 'Freight Cost Dashboard'),
            ('bom:dash_freight_cost', 'Freight Cost Dashboard'),
        ]
        for view, feature_name in views:
            SystemLog.objects.all().delete()
            response = self.client.get(reverse(view))
            if response.status_code == 302:
                raise AssertionError(f"Redirected to {response.url}")
            self.assertEqual(response.status_code, 200)

            # Verify log capture
            logs = SystemLog.objects.filter(action=LogAction.READ, module="BOM")
            self.assertEqual(logs.count(), 1)
            log = logs.first()
            self.assertEqual(log.feature, feature_name)
            self.assertEqual(log.status, "SUCCESS")

    def test_freight_cost_dashboard_filters_and_aggregations(self):
        self.client.force_login(self.user)

        freight_2025 = FreightCost.objects.create(
            name="FRG-2025-01",
            shipping_date=timezone.datetime(2025, 5, 10).date(),
            burden_type=FreightCost.BURDEN_TYPE_OI,
        )
        FreightCostDetail.objects.create(
            freight=freight_2025,
            item_code="ITM01",
            item_description="Test Item 1",
            from_location="JAKARTA",
            to_location="BANDUNG",
            nama_cab="BANDUNG",
            expedition_name="JNE",
            group_produk="PHARMA",
            qty_freight=Decimal("10.00"),
            total_weight=Decimal("50.00"),
            total_freight=Decimal("100000.00"),
            total_cost=Decimal("120000.00"),
        )

        freight_mup = FreightCost.objects.create(
            name="FRG-2025-02",
            shipping_date=timezone.datetime(2025, 6, 15).date(),
            burden_type=FreightCost.BURDEN_TYPE_MUP,
        )
        FreightCostDetail.objects.create(
            freight=freight_mup,
            item_code="ITM02",
            item_description="Test Item 2",
            from_location="SURABAYA",
            to_location="BALI",
            nama_cab="DENPASAR",
            expedition_name="TIKI",
            group_produk="CONSUMER",
            qty_freight=Decimal("20.00"),
            total_weight=Decimal("100.00"),
            total_freight=Decimal("200000.00"),
            total_cost=Decimal("250000.00"),
        )

        # GET dashboard with 2025 filter
        response = self.client.get(reverse('bom:freight_cost_dashboard'), {"year": "2025"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("metrics", response.context)
        self.assertEqual(response.context["metrics"]["total_cost"], Decimal("370000.00"))
        self.assertEqual(response.context["metrics"]["total_weight"], Decimal("150.00"))
        self.assertEqual(response.context["metrics"]["oi_cost"], Decimal("120000.00"))
        self.assertEqual(response.context["metrics"]["mup_cost"], Decimal("250000.00"))

        # GET dashboard with Burden filter
        response_oi = self.client.get(
            reverse('bom:freight_cost_dashboard'),
            {"year": "2025", "burden_type": FreightCost.BURDEN_TYPE_OI}
        )
        self.assertEqual(response_oi.status_code, 200)
        self.assertEqual(response_oi.context["metrics"]["total_cost"], Decimal("120000.00"))
        self.assertEqual(response_oi.context["metrics"]["total_items"], 1)

    def test_seed_freight_cost_menu_and_translations_command(self):
        call_command("seed_freight_cost_menu_and_translations", force=True)

        # Verify menu item
        menu = MenuItem.objects.filter(code="BO904-DASH").first()
        self.assertIsNotNone(menu)
        self.assertEqual(menu.url, "/bom/freight-cost/freightcost/dashboard/")

        # Verify translations
        module = TranslationModule.objects.filter(code="freight_cost").first()
        self.assertIsNotNone(module)
        key = TranslationKey.objects.filter(module=module, key="dashboard_title").first()
        self.assertIsNotNone(key)


class BestEstimateCalculatorTestCase(TestCase):

    def test_to_decimal(self):
        self.assertEqual(BestEstimateCalculator.to_decimal(None), Decimal("0.00"))
        self.assertEqual(BestEstimateCalculator.to_decimal(10.5), Decimal("10.5"))
        self.assertEqual(BestEstimateCalculator.to_decimal("150"), Decimal("150"))

    def test_round(self):
        self.assertEqual(BestEstimateCalculator.round(Decimal("10.567")), Decimal("10.57"))
        self.assertEqual(BestEstimateCalculator.round(Decimal("10.564")), Decimal("10.56"))

    def test_calculate_average_value(self):
        val = BestEstimateCalculator.calculate_average_value(100, 5)
        self.assertEqual(val, Decimal("500.00"))

    def test_calculate_target_value(self):
        val = BestEstimateCalculator.calculate_target_value(150, 4)
        self.assertEqual(val, Decimal("600.00"))

    def test_calculate_be_value(self):
        val = BestEstimateCalculator.calculate_be_value(120, 10)
        self.assertEqual(val, Decimal("1200.00"))

    def test_calculate_growth(self):
        growth = BestEstimateCalculator.calculate_growth(150, 100)
        self.assertEqual(growth, Decimal("50.00"))

        growth = BestEstimateCalculator.calculate_growth(100, 0)
        self.assertEqual(growth, Decimal("0.00"))

        growth = BestEstimateCalculator.calculate_growth(50, 100)
        self.assertEqual(growth, Decimal("-50.00"))

    def test_calculate_achievement(self):
        ach = BestEstimateCalculator.calculate_achievement(80, 100)
        self.assertEqual(ach, Decimal("80.00"))

        ach = BestEstimateCalculator.calculate_achievement(120, 100)
        self.assertEqual(ach, Decimal("120.00"))

        ach = BestEstimateCalculator.calculate_achievement(80, 0)
        self.assertEqual(ach, Decimal("0.00"))

    def test_calculate_total(self):
        total = BestEstimateCalculator.calculate_total([10.5, 20.25, 5])
        self.assertEqual(total, Decimal("35.75"))

    def test_calculate_average(self):
        avg = BestEstimateCalculator.calculate_average([10.0, 20.0, 30.0])
        self.assertEqual(avg, Decimal("20.00"))
        
        avg = BestEstimateCalculator.calculate_average([])
        self.assertEqual(avg, Decimal("0.00"))


class CycleTargetImportViewTestCase(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            username="cycle-target-importer",
            password="secret",
        )
        self.group = ProductGroup.objects.create(name="Pain Relief", code="PR")
        self.subgroup = ProductSubgroup.objects.create(
            name="Topicals",
            code="TOP",
            group=self.group,
        )
        self.product = Product.objects.create(
            name="Physio Gel",
            code="PHYSIO",
            subgroup=self.subgroup,
        )
        self.am = Position.objects.create(
            name="Area Manager Alpha",
            code="AM-001",
            shortname="AMALPHA",
        )
        self.mr = Position.objects.create(
            name="Medical Representative Alpha",
            code="MR-001",
            shortname="MRALPHA",
        )
        self.rm = Position.objects.create(
            name="Regional Manager Alpha",
            code="RM-001",
            shortname="RMALPHA",
        )

    def test_import_dataframe_resolves_positions_from_code_name_and_shortname(self):
        dataframe = pd.DataFrame(
            [
                {
                    "product_code": "PHYSIO",
                    "month": "5",
                    "year": "2026",
                    "type": "reg",
                    "qty": "390",
                    "value": "7605000",
                    "am_code": "AM-001",
                    "mr_name": "Medical Representative Alpha",
                    "rm": "RMALPHA",
                    "version": "1.0",
                    "remark": "Imported without IDs",
                }
            ]
        )

        created_count, updated_count = CycleTargetImportView._import_dataframe(
            dataframe,
            self.user,
        )

        self.assertEqual(created_count, 1)
        self.assertEqual(updated_count, 0)

        target = CycleTarget.objects.get()
        self.assertEqual(target.item, self.product)
        self.assertEqual(target.am, self.am)
        self.assertEqual(target.mr, self.mr)
        self.assertEqual(target.rm, self.rm)
        self.assertEqual(target.type, "REG")
        self.assertEqual(target.version, Decimal("1.0"))

    def test_download_template_contains_position_reference_sheet(self):
        request = RequestFactory().get("/bom/cycle-targets/download-template/")
        request.user = self.user

        response = CycleTargetTemplateDownloadView().get(request)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

        workbook = load_workbook(BytesIO(response.content))
        self.assertEqual(workbook.sheetnames, ["cycle_targets", "humancapital_position"])

        input_sheet = workbook["cycle_targets"]
        self.assertEqual(
            [cell.value for cell in input_sheet[1]],
            [
                "product_code",
                "month",
                "year",
                "type",
                "qty",
                "value",
                "am",
                "mr",
                "rm",
                "version",
                "remark",
            ],
        )

        reference_sheet = workbook["humancapital_position"]
        self.assertEqual(
            [cell.value for cell in reference_sheet[1]],
            ["id", "code", "name", "shortname"],
        )
        self.assertEqual(reference_sheet.cell(row=2, column=2).value, "AM-001")


from django.test import override_settings
from django.urls import reverse
from apps.base.models.system_log_models import SystemLog, LogAction

User = get_user_model()

@override_settings(SYSTEM_LOG_SYNC=True)
class BOMViewTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(username="bomuser", password="bompassword")
        from apps.base.user_models import ForcePasswordStatus
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

    def test_dashboard_views_redirect_when_not_logged_in(self):
        views = [
            'bom:dash_distribution',
            'bom:dash_stock',
            'bom:branchstock_summary_dashboard',
            'bom:branchstock_summary_user',
        ]
        for view in views:
            response = self.client.get(reverse(view))
            self.assertEqual(response.status_code, 302)

    def test_dashboard_views_accessible_when_logged_in(self):
        self.client.force_login(self.user)
        views = [
            ('bom:dash_distribution', 'Distribution Dashboard'),
            ('bom:dash_stock', 'Stock Dashboard'),
            ('bom:branchstock_summary_dashboard', 'Branch Stock Summary Dashboard'),
            ('bom:branchstock_summary_user', 'Branch Stock Summary User Report'),
            ('bom:freight_cost_dashboard', 'Freight Cost Dashboard'),
            ('bom:dash_freight_cost', 'Freight Cost Dashboard'),
        ]
        for view, feature_name in views:
            SystemLog.objects.all().delete()
            response = self.client.get(reverse(view))
            if response.status_code == 302:
                raise AssertionError(f"Redirected to {response.url}")
            self.assertEqual(response.status_code, 200)

            # Verify log capture
            logs = SystemLog.objects.filter(action=LogAction.READ, module="BOM")
            self.assertEqual(logs.count(), 1)
            log = logs.first()
            self.assertEqual(log.feature, feature_name)
            self.assertEqual(log.status, "SUCCESS")

    def test_freight_cost_dashboard_filters_and_aggregations(self):
        from decimal import Decimal
        from django.utils import timezone
        from apps.bom.models import FreightCost, FreightCostDetail

        self.client.force_login(self.user)

        freight_2025 = FreightCost.objects.create(
            name="FRG-2025-01",
            shipping_date=timezone.datetime(2025, 5, 10).date(),
            burden_type=FreightCost.BURDEN_TYPE_OI,
        )
        FreightCostDetail.objects.create(
            freight=freight_2025,
            item_code="ITM01",
            item_description="Test Item 1",
            from_location="JAKARTA",
            to_location="BANDUNG",
            nama_cab="BANDUNG",
            expedition_name="JNE",
            group_produk="PHARMA",
            qty_freight=Decimal("10.00"),
            total_weight=Decimal("50.00"),
            total_freight=Decimal("100000.00"),
            total_cost=Decimal("120000.00"),
        )

        freight_mup = FreightCost.objects.create(
            name="FRG-2025-02",
            shipping_date=timezone.datetime(2025, 6, 15).date(),
            burden_type=FreightCost.BURDEN_TYPE_MUP,
        )
        FreightCostDetail.objects.create(
            freight=freight_mup,
            item_code="ITM02",
            item_description="Test Item 2",
            from_location="SURABAYA",
            to_location="BALI",
            nama_cab="DENPASAR",
            expedition_name="TIKI",
            group_produk="CONSUMER",
            qty_freight=Decimal("20.00"),
            total_weight=Decimal("100.00"),
            total_freight=Decimal("200000.00"),
            total_cost=Decimal("250000.00"),
        )

        # GET dashboard with 2025 filter
        response = self.client.get(reverse('bom:freight_cost_dashboard'), {"year": "2025"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("metrics", response.context)
        self.assertEqual(response.context["metrics"]["total_cost"], Decimal("370000.00"))
        self.assertEqual(response.context["metrics"]["total_weight"], Decimal("150.00"))
        self.assertEqual(response.context["metrics"]["oi_cost"], Decimal("120000.00"))
        self.assertEqual(response.context["metrics"]["mup_cost"], Decimal("250000.00"))

        # GET dashboard with Burden filter
        response_oi = self.client.get(
            reverse('bom:freight_cost_dashboard'),
            {"year": "2025", "burden_type": FreightCost.BURDEN_TYPE_OI}
        )
        self.assertEqual(response_oi.status_code, 200)
        self.assertEqual(response_oi.context["metrics"]["total_cost"], Decimal("120000.00"))
        self.assertEqual(response_oi.context["metrics"]["total_items"], 1)

    def test_seed_freight_cost_menu_and_translations_command(self):
        from django.core.management import call_command
        from apps.cms.models.menu_system_models import MenuItem
        from apps.base.models.translation_models import TranslationModule, TranslationKey

        call_command("seed_freight_cost_menu_and_translations", force=True)

        # Verify menu item
        menu = MenuItem.objects.filter(code="BO904-DASH").first()
        self.assertIsNotNone(menu)
        self.assertEqual(menu.url, "/bom/freight-cost/freightcost/dashboard/")

        # Verify translations
        module = TranslationModule.objects.filter(code="freight_cost").first()
        self.assertIsNotNone(module)
        key = TranslationKey.objects.filter(module=module, key="dashboard_title").first()
        self.assertIsNotNone(key)


@override_settings(SYSTEM_LOG_SYNC=True)
class BranchStockFeatureTests(TestCase):
    def setUp(self):
        super().setUp()
        from apps.supplychain.models.distributions_models import BranchStock, Branch
        self.BranchStock = BranchStock
        self.Branch = Branch

        self.superuser = User.objects.create_superuser(
            username="stockadmin",
            email="stockadmin@hiveforest.com",
            password="adminpassword",
        )
        status = ForcePasswordStatus.objects.filter(user=self.superuser).first()
        if status:
            status.must_change_password = False
            status.save()

        self.branch = Branch.objects.create(
            name="Bandung Central Hub",
            code="BR-BDG-01",
            status=1,
            deleted=False,
        )

        self.stock = BranchStock.objects.create(
            branch=self.branch,
            product_name="Product Alpha Test",
            trx_date=timezone.now().date(),
            total_reg=500,
            status=1,
            deleted=False,
        )

    def test_branch_stock_urls_resolve(self):
        self.assertTrue(reverse("bom:branch_stock:branch_stock_list").endswith("/bom/stock/branch-stock/"))
        self.assertTrue(reverse("bom:branch_stock:branch_stock_data").endswith("/bom/stock/branch-stock/data/"))
        self.assertTrue(reverse("bom:branch_stock:branch_stock_add").endswith("/bom/stock/branch-stock/add/"))
        self.assertTrue(reverse("bom:branch_stock:branch_stock_export").endswith("/bom/stock/branch-stock/export/"))

    def test_branch_stock_list_unauthenticated_redirect(self):
        response = self.client.get(reverse("bom:branch_stock:branch_stock_list"))
        self.assertEqual(response.status_code, 302)

    def test_branch_stock_list_superuser_access(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("bom:branch_stock:branch_stock_list"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "bom/branch_stock/list.html")

    def test_branch_stock_ajax_datatable(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("bom:branch_stock:branch_stock_data"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("data", data)
        self.assertGreaterEqual(len(data["data"]), 1)

    def test_branch_stock_create_record(self):
        self.client.force_login(self.superuser)
        post_data = {
            "branch": self.branch.id,
            "trx_date": timezone.now().date().isoformat(),
            "product_name": "Product Beta Test",
            "total_reg": 1200,
            "status": 1,
            "remark": "Test create via view",
        }
        response = self.client.post(reverse("bom:branch_stock:branch_stock_add"), post_data)
        self.assertEqual(response.status_code, 302)

        new_stock = BranchStock.objects.filter(product_name="Product Beta Test").first()
        self.assertIsNotNone(new_stock)
        self.assertEqual(new_stock.total_reg, 1200)

        # Verify activity log recorded
        log = SystemLog.objects.filter(module="BOM", feature="Branch Stock", action=LogAction.CREATE).first()
        self.assertIsNotNone(log)

    def test_branch_stock_soft_delete_preservation(self):
        self.client.force_login(self.superuser)
        delete_url = reverse("bom:branch_stock:branch_stock_delete", args=[self.stock.pk])
        response = self.client.post(delete_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "success")

        # Verify 100% data preservation (soft delete only, not deleted from DB)
        self.stock.refresh_from_db()
        self.assertTrue(self.stock.deleted)
        self.assertIsNotNone(self.stock.dat)

        # Verify soft delete activity log
        log = SystemLog.objects.filter(module="BOM", feature="Branch Stock", action=LogAction.DELETE).first()
        self.assertIsNotNone(log)

    def test_branch_stock_export_excel(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("bom:branch_stock:branch_stock_export"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    def test_seed_branch_stock_menu_command(self):
        call_command("seed_branch_stock_menu", force=True)
        menu = MenuItem.objects.filter(code="BO-STOCK-01").first()
        self.assertIsNotNone(menu)
        self.assertEqual(menu.url, "/bom/stock/branch-stock/")
        self.assertEqual(menu.name, "Branch Stock")
        self.assertEqual(menu.module.code.upper(), "BO-STOCK")
        self.assertIn("Stock", menu.module.name)


@override_settings(SYSTEM_LOG_SYNC=True)
class WarehousePaletteFeatureTests(TestCase):
    def setUp(self):
        super().setUp()
        from apps.base.models.warehouse_models import WarehousePalette
        from apps.supplychain.models.distributions_models import Branch
        from apps.base.models.entity_models import Company

        self.superuser = User.objects.create_superuser(
            username="wpadmin",
            email="wpadmin@hiveforest.com",
            password="adminpassword",
        )
        status = ForcePasswordStatus.objects.filter(user=self.superuser).first()
        if status:
            status.must_change_password = False
            status.save()

        self.branch = Branch.objects.create(name="Surabaya Hub", code="003", status=1)
        self.company = Company.objects.create(name="PT Merapi Utama Pharma", code="MUP", status=1)
        self.palette = WarehousePalette.objects.create(
            code="003",
            name="SURABAYA",
            branch=self.branch,
            company=self.company,
            ambient_capacity=300,
            ac_room_capacity=30,
            capacity=330,
            status=1,
            deleted=False,
        )

    def test_warehouse_palettes_urls_and_views(self):
        self.client.force_login(self.superuser)
        # List view
        res = self.client.get(reverse("bom:warehouse_palettes:warehouse_palette_list"))
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "warehouse_palettes/list.html")

        # Ajax Datatable
        data_res = self.client.get(reverse("bom:warehouse_palettes:warehouse_palette_data"))
        self.assertEqual(data_res.status_code, 200)
        json_data = data_res.json()
        self.assertIn("data", json_data)
        self.assertGreaterEqual(len(json_data["data"]), 1)

    def test_seed_warehouse_palettes_translations_command(self):
        call_command("seed_warehouse_palettes_translations", force=True)
        module = TranslationModule.objects.filter(code="warehouse_palettes").first()
        self.assertIsNotNone(module)
        key = TranslationKey.objects.filter(module=module, key="page_title").first()
        self.assertIsNotNone(key)
        self.assertEqual(key.default_value, "Warehouse Palettes")


@override_settings(SYSTEM_LOG_SYNC=True)
class BestEstimateFeatureTests(TestCase):
    def setUp(self):
        super().setUp()
        self.superuser = User.objects.create_superuser(
            username="be_test_admin",
            email="be_test_admin@hiveforest.com",
            password="adminpassword",
        )
        status = ForcePasswordStatus.objects.filter(user=self.superuser).first()
        if status:
            status.must_change_password = False
            status.save()

    def test_best_estimate_views_and_menu_items(self):
        self.client.force_login(self.superuser)

        # 1. Test Worksheet View
        res_ws = self.client.get(reverse("bom:best_estimate:best_estimate_list"))
        self.assertEqual(res_ws.status_code, 200)
        self.assertTemplateUsed(res_ws, "best_estimate/list.html")
        self.assertContains(res_ws, "hf-page-container")
        self.assertContains(res_ws, "best-estimate-page")
        self.assertContains(res_ws, "be-table-card")

        # 2. Test RM Review View
        res_rm = self.client.get(reverse("bom:best_estimate:best_estimate_rm_list"))
        self.assertEqual(res_rm.status_code, 200)
        self.assertTemplateUsed(res_rm, "best_estimate/rm_dashboard.html")
        self.assertContains(res_rm, "hf-page-container")
        self.assertContains(res_rm, "best-estimate-page")


        # 3. Test Seeder Command and Menu Item assignment
        call_command("seed_best_estimate", force=True)
        menu_ws = MenuItem.objects.filter(code="BO906").first()
        self.assertIsNotNone(menu_ws)
        self.assertEqual(menu_ws.name, "Best Estimate")
        self.assertIsNotNone(menu_ws.module)

        menu_rm = MenuItem.objects.filter(code="BO906-RM").first()
        self.assertIsNotNone(menu_rm)
        self.assertEqual(menu_rm.name, "Best Estimate RM Review")
        self.assertEqual(menu_rm.module, menu_ws.module)







