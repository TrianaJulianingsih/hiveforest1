from django.test import TestCase, Client, override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from datetime import date
from decimal import Decimal

from apps.supplychain.models.distributions_models import (
    Distributor,
    BranchType,
    Branch,
    DistributorItemGroup,
    DistributorItem,
    StDistDaily,
    BranchStock,
    OrderStatus,
    OrderType,
)
from apps.supplychain.models.manufacturing_models import (
    StockStatus,
    ManufacturingItemGroup,
    ManufacturingItemSubgroup,
    ManufacturingItem,
    StMfgOts,
)
from apps.supplychain.models.distrib_orders_models import (
    OrderHeader,
    OrderDetail,
    POHeader,
    PODetail,
    DOHeader,
    DODetail,
)
from apps.supplychain.forms.branch_forms import BranchForm
from apps.base.models.system_log_models import SystemLog, LogAction
from apps.base.models.item_models import UoM
from apps.base.models.entity_models import Company
from apps.sales.models.product_models import Product, ProductGroup, ProductSubgroup
from apps.base.user_models import ForcePasswordStatus
from apps.base.models.userprofile_models import UserProfile

User = get_user_model()


@override_settings(SYSTEM_LOG_SYNC=True)
class SupplyChainModelSystemLogTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_superuser(
            username="sc_admin",
            email="sc_admin@example.com",
            password="adminpassword123",
        )
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

        self.company = Company.objects.create(name="PT Test Company", code="TC01")
        self.uom = UoM.objects.create(name="Box", code="BOX")
        self.product_group = ProductGroup.objects.create(name="Ethical", code="ETH")
        self.product_subgroup = ProductSubgroup.objects.create(name="Team A", code="TMA", group=self.product_group)
        self.product = Product.objects.create(name="Amoxicillin 500mg", code="AMX500", subgroup=self.product_subgroup)

    def test_distributor_crud_and_system_log(self):
        SystemLog.objects.all().delete()
        # CREATE
        dist = Distributor.objects.create(
            name="Distributor Utama",
            code="DIST01",
            initial="DU",
            company=self.company,
        )
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.CREATE,
                object_type="Distributor",
            ).exists()
        )

        # UPDATE
        SystemLog.objects.all().delete()
        dist.name = "Distributor Utama Updated"
        dist.save()
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.UPDATE,
                object_type="Distributor",
            ).exists()
        )

        # DELETE
        SystemLog.objects.all().delete()
        dist.delete()
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.DELETE,
                object_type="Distributor",
            ).exists()
        )

    def test_branch_and_branch_type_crud(self):
        SystemLog.objects.all().delete()
        btype = BranchType.objects.create(name="Main Branch", code="MB01", initial="MB")
        dist = Distributor.objects.create(name="Dist A", code="DA", initial="DA")
        branch = Branch.objects.create(
            name="Branch Jakarta",
            code="JKT01",
            initial="JKT",
            distributor=dist,
            type=btype,
        )
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.CREATE,
                object_type="Branch",
            ).exists()
        )

    def test_manufacturing_models_system_log(self):
        SystemLog.objects.all().delete()
        mfg_group = ManufacturingItemGroup.objects.create(name="Tablet", code="TAB", initial="TAB")
        mfg_subgroup = ManufacturingItemSubgroup.objects.create(name="Coated", code="COAT", initial="COAT", group=mfg_group)
        mfg_item = ManufacturingItem.objects.create(
            name="Mfg Paracetamol",
            code="MPAR",
            subgroup=mfg_subgroup,
            owner=self.company,
            product=self.product,
            deliveryuom=self.uom,
            stockuom=self.uom,
        )
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.CREATE,
                object_type="Manufacturingitem",
            ).exists() or SystemLog.objects.filter(
                action=LogAction.CREATE,
                object_type="ManufacturingItem",
            ).exists()
        )

    def test_order_header_and_detail_crud(self):
        SystemLog.objects.all().delete()
        status_draft = OrderStatus.objects.create(id=1, name="Draft", code="DRAFT", initial="DR")
        dist = Distributor.objects.create(name="Dist B", code="DB", initial="DB")
        ordertype = OrderType.objects.create(name="Regular", code="REG", distributor=dist)
        branch = Branch.objects.create(name="Branch Bandung", code="BDG01", distributor=dist)

        order = OrderHeader.objects.create(
            distributor=dist,
            branch=branch,
            ordertype=ordertype,
            orderno="ORD-2026-001",
            orderdate=date.today(),
            orderdue=date.today(),
            progress=status_draft,
        )
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.CREATE,
                object_type__iexact="OrderHeader",
            ).exists()
        )

        itemgroup = DistributorItemGroup.objects.create(name="Group A", code="GA", distributor=dist)
        dist_item = DistributorItem.objects.create(
            name="Dist Paracetamol",
            code="DPAR",
            distributor=dist,
            product=self.product,
            group=itemgroup,
            salesuom=self.uom,
            stockuom=self.uom,
            orderuom=self.uom,
        )

        SystemLog.objects.all().delete()
        detail = OrderDetail.objects.create(
            order=order,
            orderline="001",
            itemgroup=itemgroup,
            item=dist_item,
            qty=10,
            uom=self.uom,
            price=Decimal("15000.00"),
            amount=Decimal("150000.00"),
            progress=status_draft,
        )
        self.assertTrue(
            SystemLog.objects.filter(
                action=LogAction.CREATE,
                object_type__iexact="OrderDetail",
            ).exists()
        )


@override_settings(SYSTEM_LOG_SYNC=True)
class SupplyChainViewTests(TestCase):
    def setUp(self):
        super().setUp()
        self.client = Client()
        self.user = User.objects.create_user(
            username="sc_staff",
            password="password123",
            is_staff=True,
            is_superuser=True,
        )
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

        UserProfile.objects.get_or_create(user=self.user, defaults={"language": "en"})
        self.client.force_login(self.user)

        self.status_draft = OrderStatus.objects.create(id=1, name="Draft", code="DRAFT")
        self.dist = Distributor.objects.create(name="Dist View", code="DV", initial="DV")
        self.branch = Branch.objects.create(name="Branch Surabaya", code="SUB01", distributor=self.dist)
        self.ordertype = OrderType.objects.create(name="Regular", code="REG", distributor=self.dist)
        self.order = OrderHeader.objects.create(
            distributor=self.dist,
            branch=self.branch,
            ordertype=self.ordertype,
            orderno="ORD-VIEW-001",
            orderdate=date.today(),
            orderdue=date.today(),
            progress=self.status_draft,
        )

    def test_order_list_view(self):
        response = self.client.get(reverse("supplychain:order_list"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            SystemLog.objects.filter(
                module="SupplyChain",
                feature="Order List",
                action=LogAction.READ,
            ).exists()
        )

    def test_order_view_detail(self):
        response = self.client.get(reverse("supplychain:order_view", kwargs={"pk": self.order.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            SystemLog.objects.filter(
                module="SupplyChain",
                feature="Order View Detail",
                action=LogAction.READ,
            ).exists()
        )

    def test_branch_list_view(self):
        response = self.client.get(reverse("supplychain:branch_list"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            SystemLog.objects.filter(
                module="SupplyChain",
                feature="Branch List",
                action=LogAction.READ,
            ).exists()
        )

    def test_get_branches_ajax(self):
        response = self.client.get(
            reverse("supplychain:get_branches"),
            {"distributor_id": self.dist.id},
        )
        self.assertEqual(response.status_code, 200)

    def test_get_ordertypes_ajax(self):
        response = self.client.get(
            reverse("supplychain:get_ordertypes"),
            {"distributor_id": self.dist.id},
        )
        self.assertEqual(response.status_code, 200)


@override_settings(SYSTEM_LOG_SYNC=True)
class SupplyChainFormTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_superuser(
            username="form_user",
            email="form_user@example.com",
            password="password123",
        )
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

        self.dist = Distributor.objects.create(name="Dist Form", code="DF")
        self.branch_type = BranchType.objects.create(name="HQ", code="HQ")

    def test_branch_form_validation(self):
        form_data = {
            "name": "Branch Test Form",
            "code": "BTF01",
            "initial": "BTF",
            "distributor": self.dist.id,
            "type": self.branch_type.id,
            "has_sales": True,
            "has_stock": True,
            "has_order": True,
        }
        form = BranchForm(data=form_data)
        self.assertTrue(form.is_valid(), form.errors)


@override_settings(SYSTEM_LOG_SYNC=True)
class SupplyChainCustomerModelTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_superuser(
            username="cust_admin",
            email="cust_admin@example.com",
            password="adminpassword123",
        )
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

        self.company = Company.objects.create(name="Otsuka Global Corp", code="OGC01")

    def test_customer_creation_with_generic_abstract_and_company(self):
        from apps.supplychain.models.customer_models import Customer
        from apps.supplychain.models.purchase_order_models import POExportHeader

        customer = Customer.objects.create(
            name="Thai Otsuka Pharmaceutical Co. Ltd.",
            code="CUST-TH-01",
            company=self.company,
            address="723 Bangpongpang, Yannawa, Bangkok 10120",
            latitude=Decimal("13.69241800000000"),
            longitude=Decimal("100.54128500000000"),
            city="Bangkok",
            pic_name="Somchai Prasert",
            pic_phone="+66 2 295 1234",
            email="contact@thaiotsuka.co.th",
        )

        self.assertEqual(customer.name, "Thai Otsuka Pharmaceutical Co. Ltd.")
        self.assertEqual(customer.company, self.company)
        self.assertEqual(customer.longtitude, Decimal("100.54128500000000"))
        self.assertEqual(str(customer), "[CUST-TH-01] Thai Otsuka Pharmaceutical Co. Ltd.")

        # Test relation to POExportHeader
        po = POExportHeader.objects.create(
            po_no="PO-EXPORT-TH-001",
            customer=customer,
        )
        self.assertEqual(po.customer, customer)
        self.assertEqual(po.company_name, "Thai Otsuka Pharmaceutical Co. Ltd.")
        self.assertIn(po, customer.po_export_headers.all())

        # Test soft delete
        customer.delete()
        self.assertTrue(customer.deleted)
        self.assertFalse(Customer.nondeleted_objects.filter(pk=customer.pk).exists())
        self.assertTrue(Customer.objects.filter(pk=customer.pk).exists())

    def test_customer_crud_views(self):
        from apps.supplychain.models.customer_models import Customer

        self.client.force_login(self.user)

        # 1. Customer List View
        resp = self.client.get(reverse("supplychain:customer_list"))
        self.assertEqual(resp.status_code, 200)

        # 2. Customer Create View
        resp_create = self.client.post(
            reverse("supplychain:customer_add"),
            {
                "code": "CUST-EXP-TEST",
                "name": "Global Test Healthcare Corp",
                "company": self.company.pk,
                "city": "Singapore",
                "status": 1,
            },
        )
        self.assertEqual(resp_create.status_code, 302)
        new_cust = Customer.objects.filter(code="CUST-EXP-TEST").first()
        self.assertIsNotNone(new_cust)
        self.assertEqual(new_cust.name, "Global Test Healthcare Corp")

        # 3. Customer Detail View
        resp_detail = self.client.get(reverse("supplychain:customer_detail", kwargs={"pk": new_cust.pk}))
        self.assertEqual(resp_detail.status_code, 200)

        # 4. Customer Update View
        resp_edit = self.client.post(
            reverse("supplychain:customer_edit", kwargs={"pk": new_cust.pk}),
            {
                "code": "CUST-EXP-TEST",
                "name": "Global Test Healthcare Corp (Updated)",
                "company": self.company.pk,
                "city": "Singapore City",
                "status": 1,
            },
        )
        self.assertEqual(resp_edit.status_code, 302)
        new_cust.refresh_from_db()
        self.assertEqual(new_cust.name, "Global Test Healthcare Corp (Updated)")

        # 5. Customer Soft Delete View
        resp_del = self.client.post(reverse("supplychain:customer_delete", kwargs={"pk": new_cust.pk}))
        self.assertEqual(resp_del.status_code, 302)
        new_cust.refresh_from_db()
        self.assertTrue(new_cust.deleted)

    def test_customer_address_crud_views(self):
        from apps.supplychain.models.customer_models import Customer, CustomerAddress, AddressType

        self.client.force_login(self.user)
        customer = Customer.objects.create(name="HK Otsuka Test", code="HK-TST-01", company=self.company)

        # 1. Address List View
        resp = self.client.get(reverse("supplychain:customer_address_list"))
        self.assertEqual(resp.status_code, 200)

        # 2. Address Create View
        resp_create = self.client.post(
            reverse("supplychain:customer_address_add"),
            {
                "customer": customer.pk,
                "type": AddressType.SHIPMENT,
                "addressee": "HK Warehouse Facility",
                "full_address": "123 Sunning Road, Causeway Bay, Hong Kong",
                "phone_1": "+85228816299",
                "is_default": True,
                "status": 1,
            },
        )
        self.assertEqual(resp_create.status_code, 302)
        addr = CustomerAddress.objects.filter(customer=customer).first()
        self.assertIsNotNone(addr)
        self.assertEqual(addr.addressee, "HK Warehouse Facility")
        self.assertTrue(addr.is_default)

        # 3. Address Update View
        resp_edit = self.client.post(
            reverse("supplychain:customer_address_edit", kwargs={"pk": addr.pk}),
            {
                "customer": customer.pk,
                "type": AddressType.SHIPMENT,
                "addressee": "HK Warehouse Facility (Updated)",
                "full_address": "123 Sunning Road, Floor 18, Hong Kong",
                "phone_1": "+85228816299",
                "status": 1,
            },
        )
        self.assertEqual(resp_edit.status_code, 302)
        addr.refresh_from_db()
        self.assertEqual(addr.addressee, "HK Warehouse Facility (Updated)")

        # 4. Address Soft Delete View
        resp_del = self.client.post(reverse("supplychain:customer_address_delete", kwargs={"pk": addr.pk}))
        self.assertEqual(resp_del.status_code, 302)
        addr.refresh_from_db()
        self.assertTrue(addr.deleted)

    def test_customer_contact_crud_views(self):
        from apps.supplychain.models.customer_models import Customer, CustomerContact

        self.client.force_login(self.user)
        customer = Customer.objects.create(name="TOP Thailand Test", code="TOP-TST-01", company=self.company)

        # 1. Contact List View
        resp = self.client.get(reverse("supplychain:customer_contact_list"))
        self.assertEqual(resp.status_code, 200)

        # 2. Contact Create View
        resp_create = self.client.post(
            reverse("supplychain:customer_contact_add"),
            {
                "customer": customer.pk,
                "first_name": "Sung",
                "mid_name": "",
                "last_name": "Duckyong",
                "title": "Deputy Managing Director",
                "email": "sung@otsuka.hk",
                "is_primary": True,
                "status": 1,
            },
        )
        self.assertEqual(resp_create.status_code, 302)
        contact = CustomerContact.objects.filter(customer=customer).first()
        self.assertIsNotNone(contact)
        self.assertEqual(contact.first_name, "Sung")
        self.assertEqual(contact.last_name, "Duckyong")
        self.assertEqual(contact.title, "Deputy Managing Director")
        self.assertEqual(contact.full_name, "Sung Duckyong")
        self.assertTrue(contact.is_primary)

        # 3. Contact Update View
        resp_edit = self.client.post(
            reverse("supplychain:customer_contact_edit", kwargs={"pk": contact.pk}),
            {
                "customer": customer.pk,
                "first_name": "Sung",
                "last_name": "Duckyong",
                "title": "Managing Director",
                "email": "sung@otsuka.hk",
                "status": 1,
            },
        )
        self.assertEqual(resp_edit.status_code, 302)
        contact.refresh_from_db()
        self.assertEqual(contact.title, "Managing Director")

        # 4. Contact Soft Delete View
        resp_del = self.client.post(reverse("supplychain:customer_contact_delete", kwargs={"pk": contact.pk}))
        self.assertEqual(resp_del.status_code, 302)
        contact.refresh_from_db()
        self.assertTrue(contact.deleted)


class SupplyChainMenuStructureTests(TestCase):
    def test_menu_and_module_structure(self):
        from apps.cms.models.app_managers_models import ApplicationList
        from apps.cms.models.module_managers_models import ModuleList
        from apps.cms.models.menu_system_models import MenuItem

        app_sc = ApplicationList.objects.filter(code="SC").first()
        if not app_sc:
            return

        # Verify Export and Domestic modules
        mod_exp = ModuleList.objects.filter(application=app_sc, code="SC-EXP", deleted=False).first()
        mod_dom = ModuleList.objects.filter(application=app_sc, code="SC-DOM", deleted=False).first()

        self.assertIsNotNone(mod_exp, "Export module SC-EXP must exist")
        self.assertIsNotNone(mod_dom, "Domestic module SC-DOM must exist")

        # Verify Purchase Orders, Customer, Customer Address, Customer Contact are under Export
        po_menu = MenuItem.objects.filter(url="/supplychain/purchase-orders/", deleted=False).first()
        cust_menu = MenuItem.objects.filter(url="/supplychain/customers/", deleted=False).first()
        caddr_menu = MenuItem.objects.filter(url="/supplychain/customer-addresses/", deleted=False).first()
        ccon_menu = MenuItem.objects.filter(url="/supplychain/customer-contacts/", deleted=False).first()

        self.assertIsNotNone(po_menu)
        self.assertIsNotNone(cust_menu)
        self.assertIsNotNone(caddr_menu)
        self.assertIsNotNone(ccon_menu)
        self.assertEqual(po_menu.module, mod_exp)
        self.assertEqual(cust_menu.module, mod_exp)
        self.assertEqual(caddr_menu.module, mod_exp)
        self.assertEqual(ccon_menu.module, mod_exp)

        # Verify Distributor Order List is under Domestic
        order_menu = MenuItem.objects.filter(url="/supplychain/orders/", deleted=False).first()
        self.assertIsNotNone(order_menu)
        self.assertEqual(order_menu.module, mod_dom)
        self.assertEqual(order_menu.name, "Distributor Order List")

        # Verify Incoterm is under Export
        inco_menu = MenuItem.objects.filter(url="/supplychain/incoterms/", deleted=False).first()
        if inco_menu:
            self.assertEqual(inco_menu.module, mod_exp)
            self.assertEqual(inco_menu.code, "SC-EXP-INCO")


@override_settings(SYSTEM_LOG_SYNC=True)
class IncotermAndPONumberingTests(TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_superuser(
            username="sc_admin_inco",
            email="sc_admin_inco@example.com",
            password="adminpassword123",
        )
        status = ForcePasswordStatus.objects.filter(user=self.user).first()
        if status:
            status.must_change_password = False
            status.save()

        from apps.base.models.location_models import Country
        from apps.base.models.currency_models import Currency
        from apps.supplychain.models.customer_models import Customer
        from apps.supplychain.models.incoterm_models import Incoterm

        self.company = Company.objects.create(name="PT Test Company", code="TC01")
        self.currency = Currency.objects.create(name="US Dollar", code="USD", symbol="$")
        self.country_al = Country.objects.create(name="Albania", code="AL")
        self.country_sa = Country.objects.create(name="Saudi Arabia", code="SA")
        self.customer_al = Customer.objects.create(name="Albania Pharma", code="CUST-AL-01", country=self.country_al)
        self.customer_sa = Customer.objects.create(name="Saudi Pharma", code="CUST-SA-01", country=self.country_sa)
        self.incoterm_fob = Incoterm.objects.create(code="FOB", name="FOB - Free on Board")

    def test_incoterm_crud_views(self):
        from apps.supplychain.models.incoterm_models import Incoterm

        self.client.force_login(self.user)

        # 1. List View
        resp = self.client.get(reverse("supplychain:incoterm_list"))
        self.assertEqual(resp.status_code, 200)

        # 2. Create View
        resp_create = self.client.post(
            reverse("supplychain:incoterm_add"),
            {
                "code": "CIF",
                "name": "CIF - Cost, Insurance, and Freight",
                "description": "Seller pays freight and insurance",
                "status": 1,
            },
        )
        self.assertEqual(resp_create.status_code, 302)
        cif = Incoterm.objects.filter(code="CIF").first()
        self.assertIsNotNone(cif)
        self.assertEqual(cif.name, "CIF - Cost, Insurance, and Freight")

        # 3. Update View
        resp_edit = self.client.post(
            reverse("supplychain:incoterm_edit", kwargs={"pk": cif.pk}),
            {
                "code": "CIF",
                "name": "CIF - Updated Terms",
                "description": "Updated obligation description",
                "status": 1,
            },
        )
        self.assertEqual(resp_edit.status_code, 302)
        cif.refresh_from_db()
        self.assertEqual(cif.name, "CIF - Updated Terms")

        # 4. Soft Delete View
        resp_del = self.client.post(reverse("supplychain:incoterm_delete", kwargs={"pk": cif.pk}))
        self.assertEqual(resp_del.status_code, 302)
        cif.refresh_from_db()
        self.assertTrue(cif.deleted)

    def test_po_auto_numbering_grouped_by_country(self):
        from apps.supplychain.models.purchase_order_models import POExportHeader

        # Test Case 1: Albania last 008 -> next 009
        POExportHeader.objects.create(
            po_no="2026-008-AL",
            coo_no="008",
            code="AL",
            country=self.country_al,
            customer=self.customer_al,
            purchase_date=date(2026, 10, 19),
            incoterm=self.incoterm_fob,
        )

        next_coo, next_po = POExportHeader.generate_next_numbers(self.country_al, date(2026, 10, 19))
        self.assertEqual(next_coo, "009")
        self.assertEqual(next_po, "2026-009-AL")

        # Test Case 2: Saudi Arabia last 005 -> next 006
        POExportHeader.objects.create(
            po_no="2026-005-SA",
            coo_no="005",
            code="SA",
            country=self.country_sa,
            customer=self.customer_sa,
            purchase_date=date(2026, 10, 19),
            incoterm=self.incoterm_fob,
        )

        next_coo_sa, next_po_sa = POExportHeader.generate_next_numbers(self.country_sa, date(2026, 10, 19))
        self.assertEqual(next_coo_sa, "006")
        self.assertEqual(next_po_sa, "2026-006-SA")

        # Test Case 3: Model auto-save generation
        new_po = POExportHeader(
            country=self.country_al,
            customer=self.customer_al,
            currency=self.currency,
            incoterm=self.incoterm_fob,
            purchase_date=date(2026, 10, 19),
        )
        new_po.save()
        self.assertEqual(new_po.coo_no, "009")
        self.assertEqual(new_po.po_no, "2026-009-AL")
        self.assertEqual(new_po.code, "AL")

    def test_ajax_next_numbers_api(self):
        self.client.force_login(self.user)
        url = reverse("supplychain:purchase_order_next_numbers")
        resp = self.client.get(f"{url}?country_id={self.country_al.pk}&purchase_date=2026-10-19")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("status"), "success")
        self.assertTrue("coo_no" in data)
        self.assertTrue("po_no" in data)
        self.assertEqual(data.get("country_code"), "AL")



