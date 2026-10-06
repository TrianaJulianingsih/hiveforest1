from decimal import Decimal
from django.db import models
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract
from apps.base.mixins import SystemLogModelMixin


class Incoterms(models.TextChoices):
    FOB = "FOB", "FOB - Free on Board"
    CIF = "CIF", "CIF - Cost, Insurance, and Freight"
    EXW = "EXW", "EXW - Ex Works"
    FCA = "FCA", "FCA - Free Carrier"
    CPT = "CPT", "CPT - Carriage Paid To"
    CIP = "CIP", "CIP - Carriage and Insurance Paid to"
    DAP = "DAP", "DAP - Delivered at Place"
    DPU = "DPU", "DPU - Delivered at Place Unloaded"
    DDP = "DDP", "DDP - Delivered Duty Paid"
    CFR = "CFR", "CFR - Cost and Freight"
    FAS = "FAS", "FAS - Free Alongside Ship"


# ╔══════════════════════════════════════════════════════════════╗
# ║  Name: POExportHeader                                        ║
# ║  Type: Model                                                 ║
# ║  Purpose: Purchase Order Export Header (Supply Chain)        ║
# ╟──────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/models/purchase_order_models.py      ║
# ║  Created: Sep/25-2026 by Faisal S                            ║
# ║  Updates: Sep/28-2026 Header/Detail Refactoring              ║
# ╚══════════════════════════════════════════════════════════════╝
class POExportHeader(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Code"),
    )
    po_no = models.CharField(
        max_length=100,
        db_index=True,
        verbose_name=_("PO Number"),
        help_text=_("Purchase Order Number"),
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
        help_text=_("Certificate of Origin Number"),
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
    incoterms = models.CharField(
        max_length=30,
        choices=Incoterms.choices,
        default=Incoterms.FOB,
        verbose_name=_("Incoterms"),
        help_text=_("International Commercial Terms (e.g. FOB, CIF, EXW)"),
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
    def total_qty(self):
        return sum(d.qty for d in self.details.filter(deleted=False)) or Decimal("0.00")

    @property
    def total_amount(self):
        return sum(d.total for d in self.details.filter(deleted=False)) or Decimal("0.0000")

    @property
    def items_count(self):
        return self.details.filter(deleted=False).count()

    def save(self, *args, **kwargs):
        if self.po_no:
            self.name = self.po_no
            if not self.code:
                self.code = self.po_no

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
