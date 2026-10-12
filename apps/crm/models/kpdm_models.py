from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from django.db.models import Q, F
from django.utils.translation import gettext_lazy as _
from apps.base.models.abstract_models import GenericAbstract
from apps.base.models.people_models import Person
from apps.sales.models.customer_models import Customer
from django_currentuser.middleware import get_current_authenticated_user
from apps.base.mixins import SystemLogModelMixin

class KPDMContact(SystemLogModelMixin, GenericAbstract):
    person = models.OneToOneField(Person, on_delete=models.CASCADE, null=True, blank=True, verbose_name='Person')

    class Meta:
        verbose_name = 'KPDM Contact'
        verbose_name_plural = 'KPDM Contacts'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    @property
    def full_name(self):
        """Menggabungkan prefix, nama utama, dan suffix dari Person."""
        if self.person:
            return self.person.full_name_with_titles
        return self.name or "-"

    def __str__(self):
        return f"{self.full_name}"
    
    def save(self, *args, **kwargs):
        if self.person:
            self.name = self.person.name
        super().save(*args, **kwargs)
    
class KPDMCustomer(SystemLogModelMixin, GenericAbstract):
    kpdm = models.ForeignKey(KPDMContact, on_delete=models.CASCADE, related_name='customer_links', verbose_name='KPDM')
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='kpdm_links', verbose_name='Customer')
    assigned_by = models.ForeignKey('auth.user', on_delete=models.SET_NULL, null=True, blank=True, editable=False, verbose_name='Assigned by')
    assigned_at = models.DateTimeField(auto_now_add=True, blank=True, null=True, verbose_name='Assigned at')

    class Meta:
        unique_together = ('kpdm', 'customer')
        verbose_name = 'KPDM-Customer Link'
        verbose_name_plural = 'KPDM-Customer Links'
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        kpdm_name = self.kpdm.person.name if self.kpdm and self.kpdm.person else (str(self.kpdm) if self.kpdm else "-")
        customer_name = self.customer.name if self.customer else "-"
        return f"{kpdm_name}-{customer_name}"

    def save(self, *args, **kwargs):
        if not self.name:  # if display_name is blank
            kpdm_name = self.kpdm.person.name if self.kpdm and self.kpdm.person else (str(self.kpdm) if self.kpdm else "-")
            customer_name = self.customer.name if self.customer else "-"
            self.name = f"{kpdm_name}-{customer_name}"
        super().save(*args, **kwargs)

class KPDMTitle(GenericAbstract):
    TYPE_STRUCTURAL = 1
    TYPE_FUNCTIONAL = 2
    TYPE_CHOICES = (
        (TYPE_STRUCTURAL, "Structural"),
        (TYPE_FUNCTIONAL, "Functional"),
    )

    code = models.CharField(max_length=10, null=False, blank=True, default="", verbose_name="Code")
    short_name = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Short Name")
    initial = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Initial")
    type = models.PositiveSmallIntegerField(
        choices=TYPE_CHOICES,
        default=TYPE_STRUCTURAL,
        verbose_name="Type",
    )

    class Meta:
        verbose_name = 'KPDM Title'
        verbose_name_plural = 'KPDM Titles'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return f"{self.short_name} - {self.name}"

    def _generate_code(self):
        prefix = "KTL"
        next_number = 1

        existing_codes = KPDMTitle.objects.filter(code__startswith=prefix).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)

        return f"{prefix}{next_number:07d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()

        super().save(*args, **kwargs)

class KPDMDepartment(GenericAbstract):
    code = models.CharField(max_length=10, null=False, blank=True, default="", verbose_name="Code")
    short_name = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Short Name")
    initial = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Initial")

    class Meta:
        verbose_name = 'KPDM Department'
        verbose_name_plural = 'KPDM Departments'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return f"{self.name}" 

    def _generate_code(self):
        prefix = "KDP"
        next_number = 1

        existing_codes = KPDMDepartment.objects.filter(code__startswith=prefix).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)

        return f"{prefix}{next_number:07d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()

        super().save(*args, **kwargs)

class KPDMProgram(GenericAbstract):
    department = models.ForeignKey(KPDMDepartment, on_delete=models.CASCADE, related_name='programs', verbose_name='Department', null=True, blank=True)
    group = models.ForeignKey('sales.ProductGroup', on_delete=models.CASCADE, related_name='kpdm_programs', verbose_name='Group', null=True, blank=True)
    sub_group = models.ForeignKey('sales.ProductSubGroup', on_delete=models.CASCADE, related_name='sub_group', verbose_name='Sub Group', null=True, blank=True)
    products = models.ManyToManyField('sales.Product', blank=True, related_name='kpdm_programs', verbose_name='Products')
    code = models.CharField(max_length=10, null=False, blank=True, default="", verbose_name="Code")
    short_name = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Short Name")
    initial = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Initial")

    class Meta:
        verbose_name = 'KPDM Program'
        verbose_name_plural = 'KPDM Programs'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"

    def _generate_code(self):
        prefix = "KPR"
        next_number = 1

        existing_codes = KPDMProgram.objects.filter(code__startswith=prefix).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)

        return f"{prefix}{next_number:07d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()

        super().save(*args, **kwargs)

class KPDMProgress(GenericAbstract):
    code = models.CharField(max_length=10, null=False, blank=True, default="", verbose_name="Code")
    short_name = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Short Name")
    initial = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Initial")

    class Meta:
        verbose_name = 'KPDM Progress'
        verbose_name_plural = 'KPDM Progress'
        ordering = ('id',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        return f"{self.name}"

    def _generate_code(self):
        prefix = "KPP"
        next_number = 1

        existing_codes = KPDMProgress.objects.filter(code__startswith=prefix).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)

        return f"{prefix}{next_number:07d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()

        super().save(*args, **kwargs)


class KPDMCompetitor(GenericAbstract):
    code = models.CharField(max_length=10, null=False, blank=True, default="", verbose_name="Code")
    market_product = models.ForeignKey('crm.MarketProduct', on_delete=models.PROTECT, null=True, blank=True, related_name='kpdm_competitors', verbose_name='Market Product')

    class Meta:
        verbose_name = 'KPDM Competitor'
        verbose_name_plural = 'KPDM Competitors'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def __str__(self):
        if self.market_product:
            company_name = self.market_product.market_company.name if self.market_product.market_company else "Unknown Company"
            return f"{self.market_product.name} - {company_name}"
        return self.name or f"Competitor {self.code}"

    def _generate_code(self):
        prefix = "KPC"
        next_number = 1

        existing_codes = KPDMCompetitor.objects.filter(code__startswith=prefix).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)

        return f"{prefix}{next_number:07d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()
        if self.market_product:
            self.name = self.market_product.name[:100]
        super().save(*args, **kwargs)

class KPDMTender(GenericAbstract):
    STATUS_ONGOING = 0
    STATUS_DONE = 1
    STATUS_CANCELLED = 2
    TENDER_STATUS_CHOICES = (
        (STATUS_ONGOING, 'On Progress'),
        (STATUS_DONE, 'Done'),
        (STATUS_CANCELLED, 'Cancel'),
    )

    assignment = models.ForeignKey(
        'KPDMAssignment',
        on_delete=models.CASCADE,
        related_name='tenders',
        verbose_name='Assignment',
    )
    tender_value = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Tender Value',
    )
    kompetitor = models.ManyToManyField(
        'KPDMCompetitor',
        through='KPDMTenderCompetitor',
        blank=True,
        related_name='tenders',
        verbose_name='Kompetitor',
    )
    tender_status = models.PositiveSmallIntegerField(
        choices=TENDER_STATUS_CHOICES,
        default=STATUS_ONGOING,
        verbose_name='Tender Status',
    )

    @property
    def kompetitor_display(self):
        if not self.pk:
            return ''
        parts = []
        for tc in self.tender_competitors.select_related('competitor').all():
            comp_str = str(tc.competitor)
            if tc.value is not None:
                val_formatted = f"Rp {int(tc.value):,}".replace(",", ".")
                comp_str += f" ({val_formatted})"
            parts.append(comp_str)
        return ', '.join(parts)

    @property
    def kompetitor_id_list(self):
        if not self.pk:
            return []
        return list(self.kompetitor.values_list('pk', flat=True))

    @property
    def kompetitor_values_json(self):
        import json
        vals = {
            str(tc.competitor_id): str(int(tc.value)) if tc.value is not None else ''
            for tc in self.tender_competitors.all()
        }
        return json.dumps(vals)

    def __str__(self):
        return f"{self.name} - {self.get_tender_status_display()}"


class KPDMTenderCompetitor(models.Model):
    tender = models.ForeignKey(
        'KPDMTender',
        on_delete=models.CASCADE,
        related_name='tender_competitors',
        verbose_name='Tender',
    )
    competitor = models.ForeignKey(
        'KPDMCompetitor',
        on_delete=models.CASCADE,
        related_name='tender_competitors',
        verbose_name='Kompetitor',
    )
    value = models.DecimalField(
        max_digits=18,
        decimal_places=2,
        null=True,
        blank=True,
        verbose_name='Nilai Penawaran Kompetitor',
    )

    @property
    def value_display(self):
        if self.value is None:
            return ""
        return f"Rp {int(self.value):,}".replace(",", ".")

    class Meta:
        verbose_name = 'Tender Competitor Value'
        verbose_name_plural = 'Tender Competitor Values'
        unique_together = ('tender', 'competitor')

    def __str__(self):
        return f"{self.tender.name} - {self.competitor} ({self.value})"

class KPDMAssignment(GenericAbstract):
    APPROVAL_PENDING = 0
    APPROVAL_APPROVED = 1
    APPROVAL_REJECTED = 2
    APPROVAL_TERMINATED = 3
    APPROVAL_STATUS_CHOICES = [
        (APPROVAL_PENDING, 'Pending'),
        (APPROVAL_APPROVED, 'Approved'),
        (APPROVAL_REJECTED, 'Rejected'),
        (APPROVAL_TERMINATED, 'Terminated'),
    ]

    customer = models.ForeignKey('sales.Customer', on_delete=models.CASCADE, related_name='kpdm_assignments', verbose_name='Customer', null=True, blank=True)
    contact = models.ForeignKey(KPDMContact, on_delete=models.CASCADE, related_name='assignments', verbose_name='Contact', null=True, blank=True)
    title_structural = models.ForeignKey(KPDMTitle, on_delete=models.SET_NULL, related_name='structural_assignments', verbose_name='Title Structural', null=True, blank=True)
    title_functional = models.ForeignKey(KPDMTitle, on_delete=models.SET_NULL, related_name='functional_assignments', verbose_name='Title Functional', null=True, blank=True)
    department = models.ForeignKey(KPDMDepartment, on_delete=models.CASCADE, related_name='assignments', verbose_name='Department', null=True, blank=True)
    program = models.ForeignKey(KPDMProgram, on_delete=models.CASCADE, related_name='assignments', verbose_name='Program', null=True, blank=False)
    code = models.CharField(max_length=20, null=False, blank=True, default="", verbose_name="Code")
    short_name = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Short Name")
    initial = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Initial")
    assigned_by = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name='kpdm_assignments_made', verbose_name='Assigned by')
    assigned_at = models.DateTimeField(auto_now_add=True, blank=True, null=True, verbose_name='Assigned at')
    effective_at = models.DateField(blank=True, null=True, verbose_name='Effective at')
    terminated_at = models.DateField(blank=True, null=True, verbose_name='Terminated at')
    approval_status = models.IntegerField(
        choices=APPROVAL_STATUS_CHOICES,
        default=APPROVAL_PENDING,
        verbose_name='Approval Status',
    )
    submitted_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True,
        editable=False, related_name='kpdm_assignments_submitted', verbose_name='Submitted by',
    )
    approved_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True,
        editable=False, related_name='kpdm_assignments_approved', verbose_name='Approved by',
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='Approved at')
    rejected_by = models.ForeignKey(
        'auth.User', on_delete=models.SET_NULL, null=True, blank=True,
        editable=False, related_name='kpdm_assignments_rejected', verbose_name='Rejected by',
    )
    rejected_at = models.DateTimeField(null=True, blank=True, verbose_name='Rejected at')
    approval_note = models.TextField(blank=True, default='', verbose_name='Approval Note')

    class Meta:
        verbose_name = 'KPDM Assignment'
        verbose_name_plural = 'KPDM Assignments'
        ordering = ('name',)
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
            ("can_approve_kpdm", "Can approve KPDM Assignment"),
            ("can_submit_kpdm", "Can submit KPDM Assignment for approval"),
        ]

    def __str__(self):
        contact_name = self.contact.person.name if self.contact and self.contact.person else "-"
        customer_name = self.customer.name if self.customer else "-"
        title_structural_name = self.title_structural.name if self.title_structural else ""
        title_functional_name = self.title_functional.name if self.title_functional else ""
        titles = []
        if title_structural_name:
            titles.append(title_structural_name)
        if title_functional_name:
            titles.append(title_functional_name)
        title_display = " & ".join(titles) if titles else "-"
        department_shortname = self.department.short_name if self.department and self.department.short_name else "-"
        return f"{contact_name} ({title_display}) | {customer_name} | {department_shortname}"

    @property
    def titles_display(self):
        titles = []
        if self.title_structural:
            titles.append(self.title_structural.name)
        if self.title_functional:
            titles.append(self.title_functional.name)
        return " & ".join(titles) if titles else "-"

    def _generate_code(self):
        prefix = "KAS"
        next_number = 1

        existing_codes = KPDMAssignment.objects.filter(code__startswith=prefix).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            numeric_part = existing_code[len(prefix):]
            if numeric_part.isdigit():
                next_number = max(next_number, int(numeric_part) + 1)

        return f"{prefix}{next_number:07d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()
        if not self.name:
            contact_name = self.contact.person.name if self.contact and self.contact.person else (str(self.contact) if self.contact else "")
            customer_name = self.customer.name if self.customer else ""
            self.name = f"{contact_name} - {customer_name}"
        if not self.assigned_by:
            self.assigned_by = get_current_authenticated_user()
        if not self.effective_at:
            self.effective_at = timezone.localdate()
        super().save(*args, **kwargs)

class KPDMVisitTarget(GenericAbstract):
    code = models.CharField(max_length=50, null=False, blank=True, default="", verbose_name="Code")
    year = models.PositiveSmallIntegerField(verbose_name="Year")
    month = models.PositiveSmallIntegerField(
        verbose_name="Month",
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    target_count = models.PositiveSmallIntegerField(verbose_name="Target Count")
    effective_at = models.DateTimeField(default=timezone.now, verbose_name="Effective At")
    terminated_at = models.DateTimeField(null=True, blank=True, verbose_name="Terminated At")

    class Meta:
        verbose_name = "Visit Target"
        verbose_name_plural = "Visit Targets"
        ordering = ("-year", "-month", "-effective_at")
        indexes = [
            models.Index(fields=["year", "month"]),
            models.Index(fields=["year", "month", "terminated_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(month__gte=1) & Q(month__lte=12),
                name="crm_visit_target_month_range",
            ),
            models.CheckConstraint(
                condition=Q(terminated_at__isnull=True) | Q(terminated_at__gt=F("effective_at")),
                name="crm_visit_target_terminated_after_effective",
            ),
            models.UniqueConstraint(
                fields=["year", "month"],
                condition=Q(terminated_at__isnull=True, deleted=False),
                name="crm_visit_target_unique_active_period",
            ),
        ]

    def __str__(self):
        return f"{self.target_count}"

    def clean(self):
        super().clean()

        if self.terminated_at and self.terminated_at <= self.effective_at:
            raise ValidationError(
                {"terminated_at": "Terminated At must be later than Effective At."}
            )

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = f"VT-{self.year}{self.month:02d}"

        if not self.name:
            self.name = f"Visit Target {self.year}-{self.month:02d}"

        self.full_clean()
        super().save(*args, **kwargs)


class KAMVisitPlan(GenericAbstract):
    PLAN_DRAFT = 0
    PLAN_SUBMITTED = 1
    PLAN_APPROVED = 2
    PLAN_REVISE = 3
    PLAN_STATUS_CHOICES = [
        (PLAN_DRAFT, 'Draft'),
        (PLAN_SUBMITTED, 'Submitted'),
        (PLAN_APPROVED, 'Approved'),
        (PLAN_REVISE, 'Revise'),
    ]

    year = models.PositiveSmallIntegerField(verbose_name="Year")
    month = models.PositiveSmallIntegerField(
        verbose_name="Month",
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    visit_target = models.ForeignKey(
        KPDMVisitTarget, on_delete=models.SET_NULL,
        related_name='visit_plans', verbose_name='Visit Target',
        null=True, blank=True,
    )
    code = models.CharField(max_length=30, null=False, blank=True, default="", verbose_name="Code")
    plan_status = models.IntegerField(choices=PLAN_STATUS_CHOICES, default=PLAN_DRAFT, verbose_name='Plan Status')

    class Meta:
        verbose_name = 'KAM Visit Plan'
        verbose_name_plural = 'KAM Visit Plans'
        ordering = ('-year', '-month', 'name')
        constraints = [
            models.UniqueConstraint(
                fields=['cby', 'year', 'month'],
                condition=Q(deleted=False),
                name='crm_kam_visit_plan_unique_active_period_per_kam',
            ),
        ]
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
            ("can_approve_kam_visit_plan", "Can approve KAM Visit Plan"),
        ]

    def __str__(self):
        return f"{self.code} ({self.year}-{self.month:02d})"

    @property
    def target_count(self):
        return self.visit_target.target_count if self.visit_target else None

    @property
    def item_count(self):
        return self.items.count()

    @property
    def allows_only_unplanned_items(self):
        return self.plan_status in {self.PLAN_SUBMITTED, self.PLAN_APPROVED}

    def _generate_code(self):
        prefix = f"KVP-{self.year}{self.month:02d}"
        next_number = 1
        existing_codes = KAMVisitPlan.objects.filter(
            code__startswith=prefix
        ).exclude(pk=self.pk).values_list("code", flat=True)
        for existing_code in existing_codes:
            suffix = existing_code[len(prefix):]
            if suffix.startswith('-') and suffix[1:].isdigit():
                next_number = max(next_number, int(suffix[1:]) + 1)
        return f"{prefix}-{next_number:03d}"

    def save(self, *args, **kwargs):
        if not self.visit_target_id:
            try:
                self.visit_target = KPDMVisitTarget.objects.get(
                    year=self.year, month=self.month, terminated_at__isnull=True, deleted=False
                )
            except KPDMVisitTarget.DoesNotExist:
                pass
        if not self.code:
            self.code = self._generate_code()
        if not self.name:
            if hasattr(self, 'cby') and self.cby and hasattr(self.cby, 'get_full_name'):
                self.name = f"{self.cby.get_full_name()} ({self.year}/{self.month:02d})" or str(self.cby)
            elif hasattr(self, 'cby') and self.cby:
                self.name = str(self.cby)
            else:
                self.name = f"Visit Plan {self.year}/{self.month:02d}"
        super().save(*args, **kwargs)


class KAMVisitPlanItem(models.Model):
    VISIT_TYPE_PLANNED = 0
    VISIT_TYPE_UNPLANNED = 1
    VISIT_TYPE_CHOICES = [
        (VISIT_TYPE_PLANNED, 'Planned Visit'),
        (VISIT_TYPE_UNPLANNED, 'Unplanned Visit'),
    ]

    WEEK_CHOICES = [
        (1, 'Week 1'),
        (2, 'Week 2'),
        (3, 'Week 3'),
        (4, 'Week 4'),
        (5, 'Week 5'),
    ]

    ITEM_PENDING = 0
    ITEM_APPROVED = 1
    ITEM_REVISED = 2
    ITEM_STATUS_CHOICES = [
        (ITEM_PENDING, 'Submitted'),
        (ITEM_APPROVED, 'Approved'),
        (ITEM_REVISED, 'Revised'),
    ]

    plan = models.ForeignKey(KAMVisitPlan, on_delete=models.CASCADE, related_name='items', verbose_name='Plan')
    assignment = models.ForeignKey(KPDMAssignment, on_delete=models.CASCADE, related_name='visit_plan_items', verbose_name='Assignment')
    visit_type = models.IntegerField(choices=VISIT_TYPE_CHOICES, default=VISIT_TYPE_PLANNED, verbose_name='Visit Type')
    week = models.PositiveSmallIntegerField(
        choices=WEEK_CHOICES,
        verbose_name='Week',
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    progress = models.ForeignKey(
        'KPDMProgress',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='visit_plan_items',
        verbose_name='Progress'
    )
    approval_status = models.IntegerField(choices=ITEM_STATUS_CHOICES, default=ITEM_PENDING, verbose_name='Approval Status')
    revise_reason = models.TextField(null=True, blank=True, verbose_name='Revise Reason')

    @property
    def is_unplanned(self):
        return self.visit_type == self.VISIT_TYPE_UNPLANNED

    @property
    def is_approved(self):
        return self.approval_status == self.ITEM_APPROVED

    class Meta:
        verbose_name = 'Visit Plan Item'
        verbose_name_plural = 'Visit Plan Items'
        ordering = ('week', 'assignment__customer__name')

    def __str__(self):
        if self.assignment:
            assignment_str = f"{self.assignment} (Deleted)" if self.assignment.deleted else str(self.assignment)
            return f"Week {self.week}: {assignment_str}"
        return f"Week {self.week}: -"


class KAMActualVisit(GenericAbstract):
    ACTUAL_DRAFT = 0
    ACTUAL_SUBMITTED = 1
    ACTUAL_DONE = 2
    ACTUAL_STATUS_CHOICES = [
        (ACTUAL_DRAFT, 'Draft'),
        (ACTUAL_SUBMITTED, 'Submitted'),
        (ACTUAL_DONE, 'Done'),
    ]

    plan = models.ForeignKey(
        KAMVisitPlan,
        on_delete=models.CASCADE,
        related_name='actual_visits',
        verbose_name='Plan',
    )
    year = models.PositiveSmallIntegerField(verbose_name='Year')
    month = models.PositiveSmallIntegerField(
        verbose_name='Month',
        validators=[MinValueValidator(1), MaxValueValidator(12)],
    )
    code = models.CharField(max_length=30, null=False, blank=True, default='', verbose_name='Code')
    actual_status = models.IntegerField(choices=ACTUAL_STATUS_CHOICES, default=ACTUAL_DRAFT, verbose_name='Actual Status')
    submitted_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name='kam_actual_visits_submitted',
        verbose_name='Submitted by',
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='Submitted at')
    reviewed_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name='kam_actual_visits_reviewed',
        verbose_name='Reviewed by',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='Reviewed at')
    review_note = models.TextField(blank=True, default='', verbose_name='Review Note')

    class Meta:
        verbose_name = 'KAM Actual Visit'
        verbose_name_plural = 'KAM Actual Visits'
        ordering = ('-year', '-month', 'name')
        constraints = [
            models.UniqueConstraint(
                fields=['plan'],
                condition=Q(deleted=False),
                name='crm_kam_actual_visit_unique_active_plan',
            ),
        ]
        permissions = [
            ('soft_delete', 'Can delete items'),
            ('soft_restore', 'Can restore deleted items'),
            ('can_submit_kam_actual_visit', 'Can submit KAM Actual Visit'),
            ('can_review_kam_actual_visit', 'Can review KAM Actual Visit'),
        ]

    def __str__(self):
        return f"{self.code} ({self.year}-{self.month:02d})"

    @property
    def item_count(self):
        return self.items.count()

    @property
    def is_submitted(self):
        return self.actual_status == self.ACTUAL_SUBMITTED

    @property
    def submitted_item_count(self):
        return self.items.filter(item_status=KAMActualVisitItem.ITEM_SUBMITTED).count()

    def sync_submission_state(self, *, save=True):
        latest_submitted_item = (
            self.items.filter(item_status=KAMActualVisitItem.ITEM_SUBMITTED)
            .select_related('submitted_by')
            .order_by('-submitted_at', '-pk')
            .first()
        )

        if latest_submitted_item:
            self.actual_status = self.ACTUAL_SUBMITTED
            self.submitted_by = latest_submitted_item.submitted_by
            self.submitted_at = latest_submitted_item.submitted_at
        else:
            self.actual_status = self.ACTUAL_DRAFT
            self.submitted_by = None
            self.submitted_at = None

        if save and self.pk:
            self.save(update_fields=['actual_status', 'submitted_by', 'submitted_at'])

    def clean(self):
        super().clean()

        if self.plan_id and self.plan.plan_status != KAMVisitPlan.PLAN_APPROVED:
            raise ValidationError({'plan': 'Actual Visit hanya bisa dibuat dari Visit Plan yang sudah di-approve oleh NKAM.'})

    def _generate_code(self):
        prefix = f"KAV-{self.year}{self.month:02d}"
        next_number = 1
        existing_codes = KAMActualVisit.objects.filter(
            code__startswith=prefix
        ).exclude(pk=self.pk).values_list('code', flat=True)
        for existing_code in existing_codes:
            suffix = existing_code[len(prefix):]
            if suffix.startswith('-') and suffix[1:].isdigit():
                next_number = max(next_number, int(suffix[1:]) + 1)
        return f"{prefix}-{next_number:03d}"

    def save(self, *args, **kwargs):
        if self.plan_id:
            self.year = self.plan.year
            self.month = self.plan.month
        if not self.code and self.year and self.month:
            self.code = self._generate_code()
        if not self.name:
            plan_owner = getattr(self.plan, 'cby', None)
            if plan_owner and hasattr(plan_owner, 'get_full_name'):
                self.name = f"{plan_owner.get_full_name()} Actual Visit ({self.year}/{self.month:02d})" or str(plan_owner)
            elif plan_owner:
                self.name = f"{plan_owner} Actual Visit ({self.year}/{self.month:02d})"
            else:
                self.name = f"Actual Visit {self.year}/{self.month:02d}"
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.db import transaction
        user = kwargs.get('user') or get_current_authenticated_user()
        with transaction.atomic():
            for item in self.items.all():
                item.delete(user=user)
            super().delete(*args, **kwargs)



class KAMActualVisitItem(models.Model):
    ITEM_DRAFT = 0
    ITEM_SUBMITTED = 1
    ITEM_STATUS_CHOICES = [
        (ITEM_DRAFT, 'Draft'),
        (ITEM_SUBMITTED, 'Submitted'),
    ]

    actual_visit = models.ForeignKey(
        KAMActualVisit,
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='Actual Visit',
    )
    plan_item = models.ForeignKey(
        KAMVisitPlanItem,
        on_delete=models.CASCADE,
        related_name='actual_items',
        verbose_name='Plan Item',
    )
    overridden_assignment = models.ForeignKey(
        'KPDMAssignment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='actual_visit_items_overridden',
        verbose_name='Overridden Assignment',
    )
    overridden_contact_name = models.CharField(
        max_length=150,
        blank=True,
        default="",
        verbose_name="Overridden Contact Name",
    )
    visit_date = models.DateField(verbose_name='Visit Date')
    visit_time = models.TimeField(null=True, blank=True, verbose_name='Visit Time')
    meeting_place = models.CharField(max_length=255, blank=True, default="", verbose_name="Meeting Place")
    latitude = models.DecimalField(max_digits=19, decimal_places=14, null=True, blank=True, verbose_name='Latitude')
    longitude = models.DecimalField(max_digits=19, decimal_places=14, null=True, blank=True, verbose_name='Longitude')
    address = models.TextField(blank=True, default='', verbose_name='Address')
    remark = models.CharField(max_length=255, null=True, blank=True, verbose_name='Remark')
    progress = models.ForeignKey(
        KPDMProgress,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='actual_visit_items',
        verbose_name='Progress',
    )
    tender = models.ForeignKey(KPDMTender, on_delete=models.SET_NULL, null=True, blank=True, related_name='visit_items', verbose_name='Tender')
    activity = models.TextField(blank=True, default='', verbose_name='Activity')
    feedback = models.TextField(blank=True, default='', verbose_name='Feedback')
    follow_up = models.TextField(blank=True, default='', verbose_name='Follow Up')
    item_status = models.IntegerField(choices=ITEM_STATUS_CHOICES, default=ITEM_DRAFT, verbose_name='Item Status')
    submitted_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name='kam_actual_visit_items_submitted',
        verbose_name='Submitted by',
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='Submitted at')
    reviewed_by = models.ForeignKey(
        'auth.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name='kam_actual_visit_items_reviewed',
        verbose_name='Reviewed by',
    )
    reviewed_at = models.DateTimeField(null=True, blank=True, verbose_name='Reviewed at')

    class Meta:
        verbose_name = 'Actual Visit Item'
        verbose_name_plural = 'Actual Visit Items'
        ordering = ('visit_date', 'plan_item__week', 'plan_item__assignment__customer__name')

    def __str__(self):
        try:
            if getattr(self, 'plan_item_id', None):
                return f"{self.visit_date}: {self.plan_item.assignment}"
        except Exception:
            pass
        return f"{self.visit_date}: Unassigned"

    @property
    def assignment(self):
        if self.overridden_assignment_id:
            return self.overridden_assignment
        try:
            if getattr(self, 'plan_item_id', None):
                return self.plan_item.assignment
        except Exception:
            pass
        return None

    @property
    def product(self):
        assignment = self.assignment
        if assignment and assignment.program:
            program = assignment.program
            base_name = ''
            if program.sub_group and program.sub_group.name:
                base_name = program.sub_group.name
            elif program.group and program.group.name:
                base_name = program.group.name

            if program.pk and program.products.exists():
                prods = ", ".join(program.products.values_list('name', flat=True))
                return f"{base_name} ({prods})" if base_name else prods
            return base_name
        return ''

    @property
    def visit_type(self):
        try:
            if getattr(self, 'plan_item_id', None):
                return self.plan_item.visit_type
        except Exception:
            pass
        return None

    @property
    def is_submitted(self):
        return self.item_status == self.ITEM_SUBMITTED

    @property
    def tender_value(self):
        return self.tender.tender_value if self.tender else None

    @property
    def kompetitor(self):
        if self.tender:
            return self.tender.kompetitor
        return KPDMCompetitor.objects.none()

    @property
    def kompetitor_display(self):
        if self.tender:
            return self.tender.kompetitor_display
        return ''

    @property
    def kompetitor_id_list(self):
        if self.tender:
            return self.tender.kompetitor_id_list
        return []

    def delete(self, *args, **kwargs):
        from django.db import transaction
        user = kwargs.pop('user', None) or get_current_authenticated_user()
        with transaction.atomic():
            if self.overridden_assignment:
                old_override = self.overridden_assignment
                
                # Restore original planned assignment to Approved
                if self.plan_item and self.plan_item.assignment:
                    original_assignment = self.plan_item.assignment
                    original_assignment.approval_status = KPDMAssignment.APPROVAL_APPROVED
                    original_assignment.terminated_at = None
                    original_assignment.save(update_fields=['approval_status', 'terminated_at'], user=user)

                # Soft-delete the override entities
                now = timezone.now()
                for obj in [old_override, old_override.contact, getattr(old_override.contact, 'person', None) if old_override.contact else None]:
                    if obj:
                        obj.deleted = True
                        obj.dat = now
                        obj.dby = user
                        obj.save(update_fields=['deleted', 'dat', 'dby'], user=user)

            super().delete(*args, **kwargs)

    def clean(self):
        errors = {}
        plan_item = self.plan_item

        if plan_item and plan_item.visit_type == KAMVisitPlanItem.VISIT_TYPE_PLANNED:
            duplicate_qs = KAMActualVisitItem.objects.filter(
                plan_item=plan_item,
                actual_visit__deleted=False,
            ).exclude(pk=self.pk)
            if duplicate_qs.exists():
                errors['plan_item'] = 'Planned item ini sudah pernah direalisasikan.'

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        from django.db import transaction
        user = kwargs.pop('user', None) or get_current_authenticated_user()
        with transaction.atomic():
            self.full_clean()

            if self.overridden_contact_name:
                self.overridden_contact_name = self.overridden_contact_name.strip()

                if self.overridden_assignment:
                    # Update existing overridden contact person name
                    person = self.overridden_assignment.contact.person if self.overridden_assignment.contact else None
                    if person:
                        person.first_name = self.overridden_contact_name
                        person.name = self.overridden_contact_name
                        person.slug = None
                        person.save(user=user)

                    contact = self.overridden_assignment.contact
                    if contact:
                        contact.name = self.overridden_contact_name
                        contact.slug = None
                        contact.save(user=user)

                    self.overridden_assignment.name = ""
                    self.overridden_assignment.save(user=user)
                else:
                    # Look for an existing overridden assignment with the same contact name for this planned assignment
                    existing_override = (
                        KAMActualVisitItem.objects.filter(
                            plan_item__assignment=self.plan_item.assignment,
                            overridden_assignment__isnull=False,
                            overridden_assignment__contact__person__name=self.overridden_contact_name,
                            actual_visit__deleted=False,
                        )
                        .select_related('overridden_assignment')
                        .order_by('-pk')
                        .first()
                    )
                    if existing_override:
                        self.overridden_assignment = existing_override.overridden_assignment
                    else:
                        # Create Person
                        from apps.base.models.people_models import Person
                        person = Person.objects.create(
                            first_name=self.overridden_contact_name,
                            name=self.overridden_contact_name,
                            cby=user,
                        )

                        # Create KPDMContact
                        contact = KPDMContact.objects.create(
                            person=person,
                            name=person.name,
                            cby=user,
                        )

                        # Create KPDMAssignment (Pending / Unverified)
                        new_assignment = KPDMAssignment.objects.create(
                            customer=self.plan_item.assignment.customer,
                            department=self.plan_item.assignment.department,
                            program=self.plan_item.assignment.program,
                            title_structural=self.plan_item.assignment.title_structural,
                            title_functional=self.plan_item.assignment.title_functional,
                            contact=contact,
                            approval_status=KPDMAssignment.APPROVAL_PENDING,
                            cby=user,
                        )
                        self.overridden_assignment = new_assignment

                # Always make sure original planned assignment is Terminated
                if self.plan_item and self.plan_item.assignment:
                    original_assignment = self.plan_item.assignment
                    if original_assignment.approval_status != KPDMAssignment.APPROVAL_TERMINATED:
                        original_assignment.approval_status = KPDMAssignment.APPROVAL_TERMINATED
                        original_assignment.terminated_at = self.visit_date or timezone.localdate()
                        original_assignment.save(update_fields=['approval_status', 'terminated_at'], user=user)
            else:
                # If overridden_contact_name is empty but overridden_assignment exists:
                if self.overridden_assignment:
                    old_override = self.overridden_assignment
                    self.overridden_assignment = None

                    # Restore original planned assignment to Approved
                    if self.plan_item and self.plan_item.assignment:
                        original_assignment = self.plan_item.assignment
                        original_assignment.approval_status = KPDMAssignment.APPROVAL_APPROVED
                        original_assignment.terminated_at = None
                        original_assignment.save(update_fields=['approval_status', 'terminated_at'], user=user)

                    # Safely soft-delete the override entities using manual fields assignment to avoid middleware dependency
                    now = timezone.now()
                    for obj in [old_override, old_override.contact, getattr(old_override.contact, 'person', None) if old_override.contact else None]:
                        if obj:
                            obj.deleted = True
                            obj.dat = now
                            obj.dby = user
                            obj.save(update_fields=['deleted', 'dat', 'dby'], user=user)

            super().save(*args, **kwargs)
