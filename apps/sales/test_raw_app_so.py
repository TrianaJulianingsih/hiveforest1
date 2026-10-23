# ╔════════════════════════════════════════════════════════════╗
# ║  Name: test_raw_app_so                                      ║
# ║  Type: Unit Test                                           ║
# ║  Purpose: Test suite for Raw APP-SO view & datatable       ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/test_raw_app_so.py                        ║
# ║  Created: 2026-10-15 by Antigravity                        ║
# ║  Updates: Initial creation                                 ║
# ╚════════════════════════════════════════════════════════════╝
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission

from apps.sales.models.sales_models import RawAPPSO


class RawAppSoViewTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(
            username="test_raw_app_user",
            password="testpassword",
            email="test_raw_app@example.com",
        )
        perm = Permission.objects.get(codename="view_rawappso")
        self.user.user_permissions.add(perm)

        self.client = Client()
        self.client.force_login(self.user)

        self.item = RawAPPSO.objects.create(
            code="APP-TEST-001",
            name="20260906-APP-001",
            facno="0154/APP-INV/VI/2026",
            tanggal="20260906",
            kode_produk="UBT",
            produk="Ubit 100mg",
            branch="Jakarta",
            outlet="RS Medika",
            qty=10,
            faktor_kali=1.0,
            hjp=250000,
            harga=280000,
            deleted=False,
            status=1,
        )

    def test_list_view_authenticated_with_perm(self):
        response = self.client.get(reverse("sales:raw_app_so_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Raw APP-SO")

    def test_list_view_unauthenticated_redirects(self):
        self.client.logout()
        response = self.client.get(reverse("sales:raw_app_so_list"))
        self.assertEqual(response.status_code, 302)

    def test_data_view_returns_json(self):
        url = reverse("sales:raw_app_so_data") + "?draw=1&start=0&length=10"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("recordsTotal", data)
        self.assertIn("data", data)
        self.assertGreaterEqual(data["recordsTotal"], 1)

    def test_data_view_search_filter(self):
        url = reverse("sales:raw_app_so_data") + "?draw=1&start=0&length=10&search[value]=Ubit"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreaterEqual(data["recordsFiltered"], 1)
