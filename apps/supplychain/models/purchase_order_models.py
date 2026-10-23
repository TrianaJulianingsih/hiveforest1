import re
from datetime import date
from decimal import Decimal
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract
from apps.base.mixins import SystemLogModelMixin
from apps.supplychain.models.incoterm_models import Incoterms


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportHeader                                        ║
# ║  Type: Model                                                 ║
# ║  Purpose: Purchase Order Export Header (Supply Chain)        ║
# ╟──────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/models/purchase_order_models.py      ║
# ║  Created: Sep/25-2026 by Faisal S                            ║
# ║  Updates: Oct/19-2026 - Auto generate po_no & coo_no,        ║
# ║           Incoterm FK relation                               ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportHeader(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Code"),
        help_text=_("Country Code / Reference Code (relasi dari country_id)"),
    )
    po_no = models.CharField(
        max_length=100,
        db_index=True,
        verbose_name=_("PO Number"),
        help_text=_("Purchase Order Number (auto: YYYY-COO-CODE)"),
    )
    po_id = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        verbose_name=_("PO ID / Ref"),
        help_text=_("External PO ID or System Reference ID"),
    )
    country = models.ForeignKey(
        "base.Country",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="po_export_headers",
        verbose_name=_("Country"),
        help_text=_("Origin/Destination Country"),
    )
    customer = models.ForeignKey(
        "supplychain.Customer",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="po_export_headers",
        verbose_name=_("Customer / Company"),
        help_text=_("Purchasing Customer / Company"),
    )
    purchase_date = models.DateField(
        null=True,
        blank=True,
        verbose_name=_("Purchase Date"),
        help_text=_("Date the PO was issued"),
    )
    coo_no = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name=_("COO Number"),
        help_text=_("Certificate of Origin Number (auto group by country)"),
    )
    coo_date = models.DateField(
        null=True,
        blank=True,
        verbose_name=_("COO Date"),
        help_text=_("Certificate of Origin Date"),
    )
    currency = models.ForeignKey(
        "base.Currency",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="po_export_headers",
        verbose_name=_("Currency"),
        help_text=_("PO Transaction Currency"),
    )
    incoterm = models.ForeignKey(
        "supplychain.Incoterm",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="po_export_headers",
        verbose_name=_("Incoterm"),
        help_text=_("International Commercial Terms from supplychain_incoterm"),
    )
    incoterms = models.CharField(
        max_length=30,
        choices=Incoterms.choices,
        default=Incoterms.FOB,
        verbose_name=_("Incoterms (Legacy Code)"),
        help_text=_("Legacy / String fallback for Incoterms code"),
    )
    eta_requested = models.DateField(
        null=True,
        blank=True,
        verbose_name=_("ETA Requested"),
        help_text=_("Requested Estimated Time of Arrival"),
    )
    remarks = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("Remarks"),
        help_text=_("Additional notes or specifications"),
    )

    class Meta:
        db_table = "supplychain_po_export_header"
        verbose_name = _("PO Export Header")
        verbose_name_plural = _("PO Export Headers")
        ordering = ["-purchase_date", "-cat"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        country_name = self.country.name if self.country else ""
        return f"{self.po_no}" + (f" - {country_name}" if country_name else "")

    @property
    def company_name(self):
        """Returns the customer name if assigned, or empty string."""
        return self.customer.name if self.customer else ""

    @property
    def total_qty(self):
        val = getattr(self, "_annotated_total_qty", None)
        if val is not None:
            return val
        return sum(d.qty for d in self.details.filter(deleted=False)) or Decimal("0.00")

    @total_qty.setter
    def total_qty(self, value):
        self._annotated_total_qty = value

    @property
    def total_amount(self):
        val = getattr(self, "_annotated_total_amount", None)
        if val is not None:
            return val
        return sum(d.total for d in self.details.filter(deleted=False)) or Decimal("0.0000")

    @total_amount.setter
    def total_amount(self, value):
        self._annotated_total_amount = value

    @property
    def items_count(self):
        return self.details.filter(deleted=False).count()

    @classmethod
    def generate_next_numbers(cls, country, purchase_date=None, exclude_pk=None):
        """
        Generate coo_no and po_no according to the user specification:
        - coo_no: group by country dan automatis (e.g. 008 -> 009, 005 -> 006)
        - po_no: tahun-coo_no-supplychain_po_export_header.code(relasi dari country_id)
        """
        if not country:
            return "", ""

        qs = cls.objects.filter(country=country)
        if exclude_pk:
            qs = qs.exclude(pk=exclude_pk)

        max_num = 0
        for p in qs:
            if p.coo_no:
                digits = re.findall(r"\d+", str(p.coo_no))
                if digits:
                    val = int(digits[-1])
                    if val > max_num:
                        max_num = val

        next_coo_int = max_num + 1
        coo_no = f"{next_coo_int:03d}"

        year = purchase_date.year if purchase_date else date.today().year
        country_code = country.code.upper() if (country and country.code) else "XX"
        po_no = f"{year}-{coo_no}-{country_code}"
        return coo_no, po_no

    def save(self, *args, **kwargs):
        # Sync Incoterm FK and legacy CharField
        if self.incoterm:
            self.incoterms = self.incoterm.code
        elif self.incoterms:
            from apps.supplychain.models.incoterm_models import Incoterm
            inco_obj = Incoterm.objects.filter(code=self.incoterms, deleted=False).first()
            if inco_obj:
                self.incoterm = inco_obj

        # Sync country code
        country_code = self.country.code.upper() if (self.country and self.country.code) else ""
        if country_code:
            self.code = country_code

        # Auto-calculate coo_no and po_no if missing
        if self.country and (not self.coo_no or not self.po_no):
            gen_coo, gen_po = self.generate_next_numbers(
                country=self.country,
                purchase_date=self.purchase_date,
                exclude_pk=self.pk,
            )
            if not self.coo_no:
                self.coo_no = gen_coo
            if not self.po_no:
                self.po_no = gen_po

        if self.po_no:
            self.name = self.po_no
            if not self.code:
                self.code = country_code or self.po_no

        if self.remarks and not self.remark:
            self.remark = self.remarks[:255] if self.remarks else ""

        super().save(*args, **kwargs)


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportDetail                                        ║
# ║  Type: Model                                                 ║
# ║  Purpose: Purchase Order Export Line Items (Supply Chain)    ║
# ╟──────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/models/purchase_order_models.py      ║
# ║  Created: Sep/28-2026 by Faisal S                            ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportDetail(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Code"),
    )
    header = models.ForeignKey(
        "supplychain.POExportHeader",
        on_delete=models.CASCADE,
        related_name="details",
        verbose_name=_("PO Export Header"),
    )
    distributoritem = models.ForeignKey(
        "supplychain.DistributorItem",
        on_delete=models.PROTECT,
        related_name="po_export_details",
        verbose_name=_("Distributor Item"),
        help_text=_("Purchased product/item"),
    )
    item_description = models.CharField(
        max_length=200,
        null=True,
        blank=True,
        verbose_name=_("Item Description"),
    )
    qty = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=Decimal("0.00"),
        verbose_name=_("Quantity"),
        help_text=_("Order quantity"),
    )
    unit_price = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        default=Decimal("0.0000"),
        verbose_name=_("Unit Price"),
        help_text=_("Price per unit"),
    )
    total = models.DecimalField(
        max_digits=18,
        decimal_places=4,
        default=Decimal("0.0000"),
        verbose_name=_("Total Amount"),
        help_text=_("Total PO detail value (Qty * Unit Price)"),
    )
    currency = models.ForeignKey(
        "base.Currency",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="po_export_details",
        verbose_name=_("Currency"),
        help_text=_("Currency for this line item"),
    )
    remarks = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("Remarks"),
        help_text=_("Line item remarks"),
    )

    class Meta:
        db_table = "supplychain_po_export_detail"
        verbose_name = _("PO Export Detail")
        verbose_name_plural = _("PO Export Details")
        ordering = ["id"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        item_name = self.distributoritem.name if self.distributoritem else self.item_description or "Unknown Item"
        header_no = self.header.po_no if self.header else "No Header"
        return f"{header_no} - {item_name}"

    def save(self, *args, **kwargs):
        # Auto-calculate total or unit_price smartly
        if self.qty and self.unit_price and Decimal(str(self.unit_price)) > 0:
            self.total = Decimal(str(self.qty)) * Decimal(str(self.unit_price))
        elif self.total and Decimal(str(self.total)) > 0 and self.qty and Decimal(str(self.qty)) > 0 and (not self.unit_price or Decimal(str(self.unit_price)) == 0):
            self.unit_price = Decimal(str(self.total)) / Decimal(str(self.qty))
        elif self.total is None:
            self.total = Decimal("0.0000")

        # Inherit currency from header if not set
        if not self.currency_id and self.header and self.header.currency_id:
            self.currency = self.header.currency

        # Auto-populate item_description if blank
        if not self.item_description and self.distributoritem:
            self.item_description = self.distributoritem.name

        # Auto-set name & code
        header_no = self.header.po_no if self.header else ""
        item_code = self.distributoritem.code if self.distributoritem else ""
        self.name = f"{header_no} - {item_code}".strip(" -")
        if not self.code:
            self.code = self.name

        if self.remarks and not self.remark:
            self.remark = self.remarks[:255]

        super().save(*args, **kwargs)


# Backwards compatibility & Aliases
PurchaseOrderExportHeader = POExportHeader
PurchaseOrderExportDetail = POExportDetail
PurchaseOrder = POExportHeader
