# ============================================================
#  Name: Customer
#  Type: Model
#  Purpose: Master Customer Model for Supply Chain (Export)
# ╟╢
#  Path: apps/supplychain/models/customer_models.py
#  Created: Oct/19-2026 by Faisal S
#  Updates: Oct/19-2026 - Initial creation with
#            GenericAbstract, base_company FK, address, geo   
# ============================================================

from django.conf import settings
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract
from apps.base.mixins import SystemLogModelMixin


class Customer(SystemLogModelMixin, GenericAbstract):
    cby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="supplychain_customer_created",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        verbose_name="Created by",
    )
    uby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="supplychain_customer_updated",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Updated by",
    )
    dby = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="supplychain_customer_deleted",
        null=True,
        blank=True,
        editable=False,
        verbose_name="Deleted by",
    )
    code = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        db_index=True,
        verbose_name=_("Customer Code"),
        help_text=_("Unique Customer Code / Identifier"),
    )
    initial = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Initial"),
        help_text=_("Customer Initial (e.g. HKOP, TOP)"),
    )
    shortname = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Shortname"),
        help_text=_("Customer Short Name (e.g. Otsuka Hong Kong)"),
    )
    company = models.ForeignKey(
        "base.Company",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplychain_customers",
        verbose_name=_("Company"),
        help_text=_("Related Entity Company in base_company"),
    )
    address = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("Address"),
        help_text=_("Complete Office / Factory Address (Alamat)"),
    )
    building = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Building"),
    )
    street = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Street"),
    )
    city = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("City"),
    )
    postal_code = models.CharField(
        max_length=20,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Postal Code"),
    )
    country = models.ForeignKey(
        "base.Country",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplychain_customers",
        verbose_name=_("Country"),
        help_text=_("Customer Country of Origin / Operations"),
    )
    latitude = models.DecimalField(
        max_digits=19,
        decimal_places=14,
        verbose_name=_("Latitude"),
        null=True,
        blank=True,
        help_text=_("GPS Latitude coordinate"),
    )
    longitude = models.DecimalField(
        max_digits=19,
        decimal_places=14,
        verbose_name=_("Longitude"),
        null=True,
        blank=True,
        help_text=_("GPS Longitude coordinate"),
    )
    phone = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Phone"),
    )
    email = models.EmailField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name=_("Email"),
    )
    pic_name = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Contact Person (PIC)"),
    )
    pic_phone = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Contact Person Phone"),
    )
    tax_number = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Tax ID / NPWP"),
    )
    currency = models.ForeignKey(
        "base.Currency",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="supplychain_customers",
        verbose_name=_("Default Currency"),
    )
    payment_terms = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Payment Terms"),
    )

    class Meta:
        db_table = "supplychain_customer"
        verbose_name = _("Customer")
        verbose_name_plural = _("Customers")
        ordering = ["name", "code"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        code_str = f"[{self.code}] " if self.code else ""
        return f"{code_str}{self.name}".strip()

    @property
    def longtitude(self):
        """Support alias for longtitude spelling."""
        return self.longitude

    @longtitude.setter
    def longtitude(self, val):
        self.longitude = val

    def clean(self):
        if not self.slug and self.name:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            qs = Customer.objects.all()
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            while qs.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().clean()


class AddressType(models.TextChoices):
    SHIPMENT = "Shipment", _("Shipment")
    CONSIGNEE_NOTIFY = "Consignee & Notify", _("Consignee & Notify")
    CONSIGNEE = "Consignee", _("Consignee")
    NOTIFY = "Notify", _("Notify")
    BILLING = "Billing", _("Billing")
    OFFICE = "Office", _("Office")
    OTHER = "Other", _("Other")


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: CustomerAddress                                     ║
# ║  Type: Model                                               ║
# ║  Purpose: Master Customer Address for Export Shipping/Docs ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/models/customer_models.py          ║
# ║  Created: Oct/19-2026 by Faisal S                          ║
# ║  Updates: Oct/19-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝
class CustomerAddress(SystemLogModelMixin, GenericAbstract):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="addresses",
        verbose_name=_("Customer"),
        help_text=_("Related Customer in supplychain_customer"),
    )
    type = models.CharField(
        max_length=50,
        choices=AddressType.choices,
        default=AddressType.SHIPMENT,
        verbose_name=_("Address Type"),
        help_text=_("e.g. Shipment, Consignee & Notify, Billing"),
    )
    addressee = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Addressee"),
        help_text=_("Recipient Name or Consignee Company on Shipping Documents"),
    )
    full_address = models.TextField(
        null=True,
        blank=True,
        verbose_name=_("Full Address"),
        help_text=_("Complete Address for Shipping / Billing"),
    )
    postal_code = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Postal Code"),
    )
    phone_1 = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Phone 1"),
    )
    phone_2 = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Phone 2"),
    )
    fax = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Fax"),
    )
    email = models.EmailField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name=_("Email"),
    )
    website = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Website"),
    )
    is_default = models.BooleanField(
        default=False,
        verbose_name=_("Default Address"),
    )

    class Meta:
        db_table = "supplychain_customer_address"
        verbose_name = _("Customer Address")
        verbose_name_plural = _("Customer Addresses")
        ordering = ["customer", "type", "addressee"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        type_str = f"[{self.type}] " if self.type else ""
        addressee_str = self.addressee or self.name or "Address"
        return f"{self.customer.name} - {type_str}{addressee_str}"

    def clean(self):
        if not self.name:
            self.name = f"{self.type} - {self.addressee or self.customer.name}"
        if not self.slug:
            base_slug = slugify(f"{self.customer_id}-{self.type}-{self.addressee or 'addr'}")
            slug = base_slug
            counter = 1
            qs = CustomerAddress.objects.all()
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            while qs.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().clean()


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: CustomerContact                                     ║
# ║  Type: Model                                               ║
# ║  Purpose: Master Customer Contact Directory for Export SC  ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/supplychain/models/customer_models.py          ║
# ║  Created: Oct/19-2026 by Faisal S                          ║
# ║  Updates: Oct/19-2026 - Initial creation                   ║
# ╚════════════════════════════════════════════════════════════╝
class CustomerContact(SystemLogModelMixin, GenericAbstract):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name="contacts",
        verbose_name=_("Customer"),
        help_text=_("Related Customer in supplychain_customer"),
    )
    first_name = models.CharField(
        max_length=100,
        verbose_name=_("First Name"),
    )
    mid_name = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Middle Name"),
    )
    last_name = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Last Name"),
    )
    title = models.CharField(
        max_length=150,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Job Title / Position"),
        help_text=_("e.g. Deputy Managing Director"),
    )
    phone = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Office Phone"),
    )
    mobile = models.CharField(
        max_length=50,
        null=True,
        blank=True,
        default="",
        verbose_name=_("Mobile Phone"),
    )
    email = models.EmailField(
        max_length=100,
        null=True,
        blank=True,
        verbose_name=_("Email"),
    )
    is_primary = models.BooleanField(
        default=False,
        verbose_name=_("Primary Contact"),
    )

    class Meta:
        db_table = "supplychain_customer_contact"
        verbose_name = _("Customer Contact")
        verbose_name_plural = _("Customer Contacts")
        ordering = ["customer", "last_name", "first_name"]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    @property
    def full_name(self):
        parts = [self.first_name, self.mid_name, self.last_name]
        return " ".join([p.strip() for p in parts if p and p.strip()])

    def __str__(self):
        title_str = f" ({self.title})" if self.title else ""
        return f"{self.full_name}{title_str} - {self.customer.name}"

    def clean(self):
        if not self.name:
            self.name = self.full_name or "Contact"
        if not self.slug:
            base_slug = slugify(f"{self.customer_id}-{self.name}")
            slug = base_slug
            counter = 1
            qs = CustomerContact.objects.all()
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            while qs.filter(slug=slug).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().clean()

