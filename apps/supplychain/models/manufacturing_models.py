from django.db import models
from apps.base.models.abstract_models import GenericAbstract
from apps.base.mixins import SystemLogModelMixin
from django.utils.text import slugify


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: StockStatus                                         ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain stock status lookup                      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝   
class StockStatus(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=20, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Stock Status"
        verbose_name_plural = "Stock Statuses"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ManufacturingItem                                   ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain manufacturing items                      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates: Sep/17-2026 by dsuherdi                          ║
# ║           Sep/28-2026 by dsuherdi (qad_cat, qad_uat)       ║
# ╚════════════════════════════════════════════════════════════╝         
class ManufacturingItem(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=20, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")
    subgroup = models.ForeignKey("ManufacturingItemSubGroup", on_delete=models.CASCADE, default="", null=True, blank=True, verbose_name="Subgroup")
    owner = models.ForeignKey("base.Company", on_delete=models.CASCADE, default="", null=True, blank=True, verbose_name="Owner")
    product = models.ForeignKey("sales.Product", on_delete=models.CASCADE, default="", null=True, blank=True, verbose_name="Product")
    deliveryuom = models.ForeignKey("base.UoM", on_delete=models.CASCADE, default="", null=True, blank=True, verbose_name="Delivery UoNM", related_name='mfgitem_delivery_uom')
    stockuom = models.ForeignKey("base.UoM", on_delete=models.CASCADE, default="", null=True, blank=True, verbose_name="Stock UoNM", related_name='mfgitem_stock_uom')
    destination = models.CharField(max_length=50, null=True, blank=True, verbose_name="Destination")
    pt_group = models.CharField(max_length=50, null=True, blank=True, verbose_name="PT Group")
    prod_line = models.CharField(max_length=50, null=True, blank=True, verbose_name="Prod Line")
    draw = models.CharField(max_length=100, null=True, blank=True, verbose_name="Draw")
    location = models.CharField(max_length=100, null=True, blank=True, verbose_name="Location")
    pm_code = models.CharField(max_length=50, null=True, blank=True, verbose_name="PM Code")
    um = models.CharField(max_length=50, null=True, blank=True, verbose_name="UM")
    size = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, verbose_name="Size")
    size_um = models.CharField(max_length=50, null=True, blank=True, verbose_name="Size UM")
    net_wt = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, verbose_name="Net Wt")
    net_wt_um = models.CharField(max_length=50, null=True, blank=True, verbose_name="Net Wt UM")
    ship_wt = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, verbose_name="Ship Wt")
    ship_wt_um = models.CharField(max_length=50, null=True, blank=True, verbose_name="Ship Wt UM")
    ord_pol = models.CharField(max_length=50, null=True, blank=True, verbose_name="Ord Pol")
    ord_qty = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, verbose_name="Ord Qty")
    ord_per = models.IntegerField(null=True, blank=True, verbose_name="Ord Per")
    batch = models.DecimalField(max_digits=12, decimal_places=4, null=True, blank=True, verbose_name="Batch")
    selflife = models.IntegerField(null=True, blank=True, verbose_name="Selflife")
    mrp = models.BooleanField(null=True, blank=True, verbose_name="MRP")
    chr01 = models.CharField(max_length=50, null=True, blank=True, verbose_name="Chr01")
    chr04 = models.CharField(max_length=50, null=True, blank=True, verbose_name="Chr04")
    chr05 = models.CharField(max_length=50, null=True, blank=True, verbose_name="Chr05")
    chr06 = models.CharField(max_length=50, null=True, blank=True, verbose_name="Chr06")
    chr10 = models.CharField(max_length=50, null=True, blank=True, verbose_name="Chr10")
    taxable = models.BooleanField(null=True, blank=True, verbose_name="Taxable")
    taxc = models.CharField(max_length=50, null=True, blank=True, verbose_name="Taxc")
    added_date = models.DateField(null=True, blank=True, verbose_name="Added Date")
    mod_date = models.DateField(null=True, blank=True, verbose_name="Mod Date")
    qad_cat = models.DateTimeField(null=True, blank=True, verbose_name="QAD Created at")
    qad_uat = models.DateTimeField(null=True, blank=True, verbose_name="QAD Updated at")
    source_file = models.CharField(max_length=255, null=True, blank=True, verbose_name="Source File")

    class Meta:
        verbose_name = "Manufacturing Item"
        verbose_name_plural = "Manufacturing Items"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]

    def clean(self):
        base_slug = slugify(self.name)
        slug = base_slug
        counter = 1

        qs = ManufacturingItem.objects.all()
        if self.pk:
            qs = qs.exclude(pk=self.pk)

        while qs.filter(slug=slug).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        self.slug = slug

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ManufacturingItemSubgroup                           ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain manufacturing item subgroup              ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝  
class ManufacturingItemSubgroup(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=20, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")
    group = models.ForeignKey("ManufacturingItemGroup", on_delete=models.CASCADE, default="", null=True, blank=True, verbose_name="Group")

    class Meta:
        verbose_name = "Manufacturing Item Subgroup"
        verbose_name_plural = "Manufacturing Item Subgroups"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: ManufacturingItemGroup                              ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain manufacturing item group                 ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: ? by Setiadji                                    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝ 
class ManufacturingItemGroup(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=20, null=False, default="", verbose_name="Code")
    initial = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Initial")
    shortname = models.CharField(max_length=50, null=True, blank=True, default="", verbose_name="Shortname")

    class Meta:
        verbose_name = "Manufacturing Item Group"
        verbose_name_plural = "Manufacturing Item Groups"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: StMftOts                                            ║
# ║  Type: Model                                               ║
# ║  Purpose: Contain distributor daily stock balance          ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Jul/24 by Noval                                  ║
# ║  Updates:       by Noval                                   ║
# ╚════════════════════════════════════════════════════════════╝ 
class StMfgOts(SystemLogModelMixin, GenericAbstract):
    code = models.CharField(max_length=225, null=False, verbose_name="Code")
    item_number = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="Item Number")
    item = models.ForeignKey('ManufacturingItem', on_delete=models.SET_NULL, verbose_name="Item", null=True, blank=True)
    description = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="Description")
    inv_status = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="Invoice Status")
    lot_serial = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="Lot Serial")
    palet_id = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="Palet Id")
    location = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="location")
    exp_date = models.DateField(null=True, blank=True, verbose_name="Exp Date")
    qty_oh = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Qty On Hand")
    qty_box = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Qty Box")
    vol_kubik = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Vol Kubik")
    berat_ton = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Berat Ton")
    size = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True, verbose_name="Size")
    size_um = models.CharField(max_length=225, null=True, blank=True, default="", verbose_name="Size UM")
    product_line = models.IntegerField(null=True, blank=True, verbose_name="Product Line")
    stock_type = models.CharField(max_length=15, null=True, blank=True, default="", verbose_name="Stock Type")

    class Meta:
        verbose_name = "Stock OTS Manufacture"
        verbose_name_plural = "Stock OTS Manufactures"
        permissions = [
            ("soft_delete", "Can delete items"),
            ("soft_restore", "Can restore deleted items"),
        ]


QAD_DESTINATION_CHOICES = [
    ("DOM", "Domestic"),
    ("EXP", "Export"),
]

# ╔════════════════════════════════════════════════════════════╗
# ║  Name: DeliveryOrder                                        ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD delivery order staging (tr_hist / oi_do_ho) ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class DeliveryOrder(models.Model):
    oid_lgd_mstr = models.CharField(max_length=30, null=True, blank=True)
    oid_tr_hist = models.CharField(max_length=30, primary_key=True)
    tr_addr = models.CharField(max_length=100, null=True, blank=True)
    tr_assay = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_auto_install = models.BooleanField(null=True, blank=True)
    tr_bdn_std = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_begin_qoh = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_covered_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_cprice = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_curr = models.CharField(max_length=100, null=True, blank=True)
    tr_date = models.DateField(null=True, blank=True)
    tr_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_dec03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_dec04 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_dec05 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_domain = models.CharField(max_length=100, null=True, blank=True)
    tr_effdate = models.DateField(null=True, blank=True)
    tr_expire = models.DateField(null=True, blank=True)
    tr_ex_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_ex_rate2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_exru_seq = models.IntegerField(null=True, blank=True)
    tr_fldchg_cmtindx = models.IntegerField(null=True, blank=True)
    tr_gl_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_intercompanyref = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_last_date = models.DateField(null=True, blank=True)
    tr_lbr_std = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_line = models.IntegerField(null=True, blank=True)
    tr_loc = models.CharField(max_length=100, null=True, blank=True)
    tr_loc_begin = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_log01 = models.BooleanField(null=True, blank=True)
    tr_log02 = models.BooleanField(null=True, blank=True)
    tr_lot = models.CharField(max_length=50, null=True, blank=True)
    tr_msg = models.IntegerField(null=True, blank=True)
    tr_mtl_std = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_nbr = models.CharField(max_length=100, null=True, blank=True)
    tr_ord_rev = models.IntegerField(null=True, blank=True)
    tr_ovh_std = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_part = models.CharField(max_length=100, null=True, blank=True)
    tr_pc_sequence = models.IntegerField(null=True, blank=True)
    tr_per_date = models.DateField(null=True, blank=True)
    tr_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_prod_line = models.CharField(max_length=50, null=True, blank=True)
    tr_program = models.CharField(max_length=100, null=True, blank=True)
    tr_qty_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_qty_cn_adj = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_qty_loc = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_qty_req = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_qty_short = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_ref_site = models.CharField(max_length=100, null=True, blank=True)
    tr_serial = models.CharField(max_length=100, null=True, blank=True)
    tr_ship_date = models.DateField(null=True, blank=True)
    tr_ship_id = models.CharField(max_length=100, null=True, blank=True)
    tr_ship_inv_mov = models.CharField(max_length=100, null=True, blank=True)
    tr_site = models.CharField(max_length=100, null=True, blank=True)
    tr_so_job = models.CharField(max_length=100, null=True, blank=True)
    tr_status = models.CharField(max_length=100, null=True, blank=True)
    tr_sub_std = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_time = models.IntegerField(null=True, blank=True)
    tr_trnbr = models.BigIntegerField(null=True, blank=True)
    tr_type = models.CharField(max_length=100, null=True, blank=True)
    tr_um = models.CharField(max_length=100, null=True, blank=True)
    tr_upd_isb = models.BooleanField(null=True, blank=True)
    tr_userid = models.CharField(max_length=100, null=True, blank=True)
    tr_wod_op = models.IntegerField(null=True, blank=True)
    tr_wo_qty_comp = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_wo_qty_ord = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    tr_wo_yield_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_delivery_orders'
        verbose_name = 'QAD Delivery Order'
        verbose_name_plural = 'QAD Delivery Orders'
        indexes = [
            models.Index(fields=["tr_domain", "tr_trnbr"], name='idx_sc_do_key'),
        ]

    def __str__(self):
        return str(self.oid_tr_hist)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: Invoice                                              ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD invoice header staging (ih_hist / oi_invc_ho) ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class Invoice(models.Model):
    ih_batch = models.CharField(max_length=50, null=True, blank=True)
    ih_bill = models.CharField(max_length=100, null=True, blank=True)
    ih_cartons = models.IntegerField(null=True, blank=True)
    ih_cmtindx = models.IntegerField(null=True, blank=True)
    ih_comm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_comm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_comm_pct_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_comm_pct_4 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_conf_date = models.DateField(null=True, blank=True)
    ih_conrep = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_credit = models.BooleanField(null=True, blank=True)
    ih_cr_terms = models.CharField(max_length=100, null=True, blank=True)
    ih_curr = models.CharField(max_length=100, null=True, blank=True)
    ih_cust = models.CharField(max_length=100, null=True, blank=True)
    ih_custref_val = models.BooleanField(null=True, blank=True)
    ih_cust_self_bill = models.BooleanField(null=True, blank=True)
    ih_daybook = models.CharField(max_length=100, null=True, blank=True)
    ih_daybookset = models.CharField(max_length=100, null=True, blank=True)
    ih_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_disc_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_domain = models.CharField(max_length=100, null=True, blank=True)
    ih_due_date = models.DateField(null=True, blank=True)
    ih_eff_date = models.DateField(null=True, blank=True)
    ih_ent_ex = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_export_batch = models.CharField(max_length=50, null=True, blank=True)
    ih_export_time = models.IntegerField(null=True, blank=True)
    ih_ex_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_ex_rate2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_exru_seq = models.IntegerField(null=True, blank=True)
    ih_fix_pr = models.BooleanField(null=True, blank=True)
    ih_fix_rate = models.BooleanField(null=True, blank=True)
    ih_fr_min_wt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_inv_date = models.DateField(null=True, blank=True)
    ih_inv_mthd = models.CharField(max_length=100, null=True, blank=True)
    ih_inv_nbr = models.CharField(max_length=100, null=True, blank=True)
    ih_invoiced = models.BooleanField(null=True, blank=True)
    ih_invoicetotal = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_invoicetype = models.CharField(max_length=100, null=True, blank=True)
    ih_lang = models.CharField(max_length=100, null=True, blank=True)
    ih_log01 = models.BooleanField(null=True, blank=True)
    ih_mgmt_ex_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_mgmt_ex_rate2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_mod_date = models.DateField(null=True, blank=True)
    ih_nbr = models.CharField(max_length=100, null=True, blank=True)
    ih_ord_date = models.DateField(null=True, blank=True)
    ih_partial = models.BooleanField(null=True, blank=True)
    ih_prepaid = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_prep_tax = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_priced_dt = models.DateField(null=True, blank=True)
    ih_pricing_dt = models.DateField(null=True, blank=True)
    ih_primary = models.BooleanField(null=True, blank=True)
    ih_print_bl = models.BooleanField(null=True, blank=True)
    ih_print_pl = models.BooleanField(null=True, blank=True)
    ih_print_so = models.BooleanField(null=True, blank=True)
    ih_pst = models.BooleanField(null=True, blank=True)
    ih_pst_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qad01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qad02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qad03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qad04 = models.IntegerField(null=True, blank=True)
    ih_qad05_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qad05_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qadd01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qadd02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qadd03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_qadi01 = models.IntegerField(null=True, blank=True)
    ih_qadi02 = models.IntegerField(null=True, blank=True)
    ih_qadi03 = models.IntegerField(null=True, blank=True)
    ih_qadl01 = models.BooleanField(null=True, blank=True)
    ih_qadl02 = models.BooleanField(null=True, blank=True)
    ih_qadl03 = models.BooleanField(null=True, blank=True)
    ih_req_date = models.DateField(null=True, blank=True)
    ih_rev = models.IntegerField(null=True, blank=True)
    ih_rstk_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_sched = models.BooleanField(null=True, blank=True)
    ih_secondary = models.BooleanField(null=True, blank=True)
    ih_ship = models.CharField(max_length=100, null=True, blank=True)
    ih_ship_date = models.DateField(null=True, blank=True)
    ih_ship_eng = models.BooleanField(null=True, blank=True)
    ih_site = models.CharField(max_length=100, null=True, blank=True)
    ih_size = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_taxable = models.BooleanField(null=True, blank=True)
    ih_taxc = models.CharField(max_length=100, null=True, blank=True)
    ih_tax_date = models.DateField(null=True, blank=True)
    ih_tax_env = models.CharField(max_length=100, null=True, blank=True)
    ih_tax_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_tax_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_tax_pct_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_to_inv = models.BooleanField(null=True, blank=True)
    ih_trl1_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_trl2_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_trl3_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_trl_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_userid = models.CharField(max_length=100, null=True, blank=True)
    ih_weight = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_xcomm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    ih_xcomm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    oid_ih_hist = models.CharField(max_length=30, primary_key=True)
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_invoices'
        verbose_name = 'QAD Invoice'
        verbose_name_plural = 'QAD Invoices'
        indexes = [
            models.Index(fields=["ih_domain", "ih_inv_nbr", "ih_nbr"], name='idx_sc_inv_key'),
        ]

    def __str__(self):
        return str(self.oid_ih_hist)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: InvoiceItem                                          ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD invoice line staging (idh_hist)             ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class InvoiceItem(models.Model):
    idh_abnormal = models.BooleanField(null=True, blank=True)
    idh_acct = models.CharField(max_length=50, null=True, blank=True)
    idh_act_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_auto_ins = models.BooleanField(null=True, blank=True)
    idh_bo_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_bonus = models.BooleanField(null=True, blank=True)
    idh_btb_pod_line = models.IntegerField(null=True, blank=True)
    idh_btb_type = models.CharField(max_length=50, null=True, blank=True)
    idh_calc_isb = models.BooleanField(null=True, blank=True)
    idh_ca_line = models.IntegerField(null=True, blank=True)
    idh_car_load = models.BooleanField(null=True, blank=True)
    idh_cc = models.CharField(max_length=50, null=True, blank=True)
    idh_cmtindx = models.IntegerField(null=True, blank=True)
    idh_comm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_comm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_comm_pct_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_comm_pct_4 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_consume = models.BooleanField(null=True, blank=True)
    idh_covered_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_crt_int = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_cum_qty_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_cum_qty_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_cum_qty_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_cum_qty_4 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_dec03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_dec04 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_dec05 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_disc_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_domain = models.CharField(max_length=100, null=True, blank=True)
    idh_dsc_acct = models.CharField(max_length=50, null=True, blank=True)
    idh_dsc_cc = models.CharField(max_length=50, null=True, blank=True)
    idh_dsc_sub = models.CharField(max_length=50, null=True, blank=True)
    idh_due_date = models.DateField(null=True, blank=True)
    idh_excl_amd = models.BooleanField(null=True, blank=True)
    idh_fab_days = models.IntegerField(null=True, blank=True)
    idh_fixed_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_fix_pr = models.BooleanField(null=True, blank=True)
    idh_fr_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_fr_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_fr_wt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_fst_list = models.BooleanField(null=True, blank=True)
    idh_inv_cost = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_inv_nbr = models.CharField(max_length=100, null=True, blank=True)
    idh_line = models.IntegerField(null=True, blank=True)
    idh_list_pr = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_log01 = models.BooleanField(null=True, blank=True)
    idh_mod_date = models.DateField(null=True, blank=True)
    idh_mod_userid = models.CharField(max_length=100, null=True, blank=True)
    idh_nbr = models.CharField(max_length=100, null=True, blank=True)
    idh_ord_mult = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_override_lmt = models.BooleanField(null=True, blank=True)
    idh_part = models.CharField(max_length=100, null=True, blank=True)
    idh_partial = models.BooleanField(null=True, blank=True)
    idh_per_date = models.DateField(null=True, blank=True)
    idh_pl_priority = models.IntegerField(null=True, blank=True)
    idh_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_pricing_dt = models.DateField(null=True, blank=True)
    idh_prodline = models.CharField(max_length=100, null=True, blank=True)
    idh_pst = models.BooleanField(null=True, blank=True)
    idh_qad01 = models.IntegerField(null=True, blank=True)
    idh_qad02 = models.BooleanField(null=True, blank=True)
    idh_qadd01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qadd02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qadd03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qadd04 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qadd05 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qadi01 = models.IntegerField(null=True, blank=True)
    idh_qadi02 = models.IntegerField(null=True, blank=True)
    idh_qadi03 = models.IntegerField(null=True, blank=True)
    idh_qadi04 = models.IntegerField(null=True, blank=True)
    idh_qadl01 = models.BooleanField(null=True, blank=True)
    idh_qadl02 = models.BooleanField(null=True, blank=True)
    idh_qadl03 = models.BooleanField(null=True, blank=True)
    idh_qadl04 = models.BooleanField(null=True, blank=True)
    idh_qadl05 = models.BooleanField(null=True, blank=True)
    idh_qty_all = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_cons = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_exch = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_inv = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_item = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_ord = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_pend = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_per = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_pick = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_qote = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_ret = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_qty_ship = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_raw_days = models.IntegerField(null=True, blank=True)
    idh_rbkt_days = models.IntegerField(null=True, blank=True)
    idh_rbkt_mths = models.IntegerField(null=True, blank=True)
    idh_rbkt_weeks = models.IntegerField(null=True, blank=True)
    idh_ref = models.CharField(max_length=50, null=True, blank=True)
    idh_req_date = models.DateField(null=True, blank=True)
    idh_retro_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_rlse_nbr = models.CharField(max_length=50, null=True, blank=True)
    idh_sad_line = models.IntegerField(null=True, blank=True)
    idh_sched = models.BooleanField(null=True, blank=True)
    idh_sched_chgd = models.BooleanField(null=True, blank=True)
    idh_sch_mrp = models.BooleanField(null=True, blank=True)
    idh_site = models.CharField(max_length=100, null=True, blank=True)
    idh_sob_std = models.BooleanField(null=True, blank=True)
    idh_std_cost = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_sub = models.CharField(max_length=50, null=True, blank=True)
    idh_taxable = models.BooleanField(null=True, blank=True)
    idh_taxc = models.CharField(max_length=100, null=True, blank=True)
    idh_tax_env = models.CharField(max_length=100, null=True, blank=True)
    idh_tax_in = models.BooleanField(null=True, blank=True)
    idh_tax_max = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_trans_lt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_translt_hrs = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_type = models.CharField(max_length=100, null=True, blank=True)
    idh_um = models.CharField(max_length=100, null=True, blank=True)
    idh_um_conv = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_upd_isb = models.BooleanField(null=True, blank=True)
    idh_xcomm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    idh_xcomm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    oid_idh_hist = models.CharField(max_length=30, primary_key=True)
    parent = models.ForeignKey(
        'Invoice',
        on_delete=models.CASCADE,
        db_column='parent_oid',
        related_name='items',
    )
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_invoice_items'
        verbose_name = 'QAD Invoice Item'
        verbose_name_plural = 'QAD Invoice Items'
        indexes = [
            models.Index(fields=["idh_domain", "idh_inv_nbr", "idh_nbr", "idh_line"], name='idx_sc_invitem_key'),
        ]

    def __str__(self):
        return str(self.oid_idh_hist)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: SalesOrder                                           ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD sales order header staging (so_mstr / oi_so_ho) ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class SalesOrder(models.Model):
    oid_so_mstr = models.CharField(max_length=30, primary_key=True)
    so_auth_days = models.IntegerField(null=True, blank=True)
    so_auto_replenish = models.BooleanField(null=True, blank=True)
    so_bill = models.CharField(max_length=100, null=True, blank=True)
    so_bol = models.CharField(max_length=100, null=True, blank=True)
    so_bump_all = models.BooleanField(null=True, blank=True)
    so_calc_fr = models.BooleanField(null=True, blank=True)
    so_cartons = models.IntegerField(null=True, blank=True)
    so_cmtindx = models.IntegerField(null=True, blank=True)
    so_comm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_comm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_comm_pct_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_comm_pct_4 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_conf_date = models.DateField(null=True, blank=True)
    so_conrep = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_consignment = models.BooleanField(null=True, blank=True)
    so_consume = models.BooleanField(null=True, blank=True)
    so_credit = models.BooleanField(null=True, blank=True)
    so_cr_terms = models.CharField(max_length=100, null=True, blank=True)
    so_cum_acct = models.BooleanField(null=True, blank=True)
    so_curr = models.CharField(max_length=100, null=True, blank=True)
    so_cust = models.CharField(max_length=100, null=True, blank=True)
    so_custref_val = models.BooleanField(null=True, blank=True)
    so_cust_self_bill = models.BooleanField(null=True, blank=True)
    so_daybookset = models.CharField(max_length=100, null=True, blank=True)
    so_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_disc_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_domain = models.CharField(max_length=100, null=True, blank=True)
    so_due_date = models.DateField(null=True, blank=True)
    so_ent_ex = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_ex_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_ex_rate2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_exru_seq = models.IntegerField(null=True, blank=True)
    so_firm_seq_days = models.IntegerField(null=True, blank=True)
    so_fix_pr = models.BooleanField(null=True, blank=True)
    so_fix_rate = models.BooleanField(null=True, blank=True)
    so_fr_min_wt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_inc_in_rss = models.BooleanField(null=True, blank=True)
    so_incl_iss = models.BooleanField(null=True, blank=True)
    so_inv_mthd = models.CharField(max_length=100, null=True, blank=True)
    so_invoiced = models.BooleanField(null=True, blank=True)
    so_lang = models.CharField(max_length=100, null=True, blank=True)
    so_log01 = models.BooleanField(null=True, blank=True)
    so_manual_fr_terms = models.BooleanField(null=True, blank=True)
    so_max_aging_days = models.IntegerField(null=True, blank=True)
    so_merge_rss = models.BooleanField(null=True, blank=True)
    so_nbr = models.CharField(max_length=100, null=True, blank=True)
    so_ord_date = models.DateField(null=True, blank=True)
    so_partial = models.BooleanField(null=True, blank=True)
    so_pod = models.BooleanField(null=True, blank=True)
    so_prepaid = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_prep_tax = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_priced_dt = models.DateField(null=True, blank=True)
    so_pricing_dt = models.DateField(null=True, blank=True)
    so_primary = models.BooleanField(null=True, blank=True)
    so_print_bl = models.BooleanField(null=True, blank=True)
    so_print_pl = models.BooleanField(null=True, blank=True)
    so_print_so = models.BooleanField(null=True, blank=True)
    so_pst = models.BooleanField(null=True, blank=True)
    so_pst_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qad01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qad02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qad03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qad04 = models.IntegerField(null=True, blank=True)
    so_qad05_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qad05_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qadc01 = models.CharField(max_length=100, null=True, blank=True)
    so_qadd01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qadd02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qadd03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_qadi01 = models.IntegerField(null=True, blank=True)
    so_qadi02 = models.IntegerField(null=True, blank=True)
    so_qadi03 = models.IntegerField(null=True, blank=True)
    so_qadl01 = models.BooleanField(null=True, blank=True)
    so_qadl02 = models.BooleanField(null=True, blank=True)
    so_qadl04 = models.BooleanField(null=True, blank=True)
    so_reprice = models.BooleanField(null=True, blank=True)
    so_req_date = models.DateField(null=True, blank=True)
    so_rev = models.IntegerField(null=True, blank=True)
    so_reviewed = models.BooleanField(null=True, blank=True)
    so_rmks = models.CharField(max_length=500, null=True, blank=True)
    so_rss_cal_option = models.CharField(max_length=50, null=True, blank=True)
    so_sched = models.BooleanField(null=True, blank=True)
    so_secondary = models.BooleanField(null=True, blank=True)
    so_seq_order = models.BooleanField(null=True, blank=True)
    so_ship = models.CharField(max_length=100, null=True, blank=True)
    so_ship_cmplt = models.CharField(max_length=50, null=True, blank=True)
    so_ship_date = models.DateField(null=True, blank=True)
    so_ship_eng = models.BooleanField(null=True, blank=True)
    so_site = models.CharField(max_length=100, null=True, blank=True)
    so_size = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_taxable = models.BooleanField(null=True, blank=True)
    so_taxc = models.CharField(max_length=100, null=True, blank=True)
    so_tax_env = models.CharField(max_length=100, null=True, blank=True)
    so_tax_in = models.BooleanField(null=True, blank=True)
    so_tax_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_tax_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_tax_pct_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_tax_usage = models.CharField(max_length=100, null=True, blank=True)
    so_to_inv = models.BooleanField(null=True, blank=True)
    so_trade_sale = models.BooleanField(null=True, blank=True)
    so_trl1_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_trl2_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_trl3_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_userid = models.CharField(max_length=100, null=True, blank=True)
    so_weight = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_xcomm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    so_xcomm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_sales_orders'
        verbose_name = 'QAD Sales Order'
        verbose_name_plural = 'QAD Sales Orders'
        indexes = [
            models.Index(fields=["so_domain", "so_nbr"], name='idx_sc_so_key'),
        ]

    def __str__(self):
        return str(self.oid_so_mstr)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: SalesOrderItem                                       ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD sales order line staging (sod_det)          ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class SalesOrderItem(models.Model):
    oid_sod_det = models.CharField(max_length=30, primary_key=True)
    sod_abnormal = models.BooleanField(null=True, blank=True)
    sod_acct = models.CharField(max_length=50, null=True, blank=True)
    sod_act_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_alt_pkg = models.BooleanField(null=True, blank=True)
    sod_auto_ins = models.BooleanField(null=True, blank=True)
    sod_auto_replenish = models.BooleanField(null=True, blank=True)
    sod_bo_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_bonus = models.BooleanField(null=True, blank=True)
    sod_btb_pod_line = models.IntegerField(null=True, blank=True)
    sod_btb_type = models.CharField(max_length=50, null=True, blank=True)
    sod_calc_isb = models.BooleanField(null=True, blank=True)
    sod_ca_line = models.IntegerField(null=True, blank=True)
    sod_car_load = models.BooleanField(null=True, blank=True)
    sod_cc = models.CharField(max_length=50, null=True, blank=True)
    sod_cmtindx = models.IntegerField(null=True, blank=True)
    sod_comm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_comm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_comm_pct_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_comm_pct_4 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_confirm = models.BooleanField(null=True, blank=True)
    sod_consignment = models.BooleanField(null=True, blank=True)
    sod_consume = models.BooleanField(null=True, blank=True)
    sod_covered_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_crt_int = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_cum_date_2 = models.DateField(null=True, blank=True)
    sod_cum_qty_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_cum_qty_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_cum_qty_3 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_cum_qty_4 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_cum_time_1 = models.IntegerField(null=True, blank=True)
    sod_cum_time_2 = models.IntegerField(null=True, blank=True)
    sod_cum_time_3 = models.IntegerField(null=True, blank=True)
    sod_cum_time_4 = models.IntegerField(null=True, blank=True)
    sod_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_dir_all = models.BooleanField(null=True, blank=True)
    sod_disc_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_domain = models.CharField(max_length=100, null=True, blank=True)
    sod_dsc_acct = models.CharField(max_length=50, null=True, blank=True)
    sod_dsc_cc = models.CharField(max_length=50, null=True, blank=True)
    sod_dsc_sub = models.CharField(max_length=50, null=True, blank=True)
    sod_due_date = models.DateField(null=True, blank=True)
    sod_fab_days = models.IntegerField(null=True, blank=True)
    sod_fixed_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_fix_pr = models.BooleanField(null=True, blank=True)
    sod_fr_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_fr_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_fr_wt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_fr_wt_um = models.CharField(max_length=100, null=True, blank=True)
    sod_fst_list = models.BooleanField(null=True, blank=True)
    sod_inv_cost = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_line = models.IntegerField(null=True, blank=True)
    sod_list_pr = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_loc = models.CharField(max_length=50, null=True, blank=True)
    sod_log01 = models.BooleanField(null=True, blank=True)
    sod_manual_fr_list = models.BooleanField(null=True, blank=True)
    sod_max_aging_days = models.IntegerField(null=True, blank=True)
    sod_mod_date = models.DateField(null=True, blank=True)
    sod_mod_userid = models.CharField(max_length=100, null=True, blank=True)
    sod_nbr = models.CharField(max_length=100, null=True, blank=True)
    sod_order_category = models.CharField(max_length=100, null=True, blank=True)
    sod_ord_mult = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_override_lmt = models.BooleanField(null=True, blank=True)
    sod_part = models.CharField(max_length=100, null=True, blank=True)
    sod_partial = models.BooleanField(null=True, blank=True)
    sod_per_date = models.DateField(null=True, blank=True)
    sod_pl_priority = models.IntegerField(null=True, blank=True)
    sod_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_pricing_dt = models.DateField(null=True, blank=True)
    sod_prodline = models.CharField(max_length=50, null=True, blank=True)
    sod_pst = models.BooleanField(null=True, blank=True)
    sod_qad01 = models.IntegerField(null=True, blank=True)
    sod_qad02 = models.BooleanField(null=True, blank=True)
    sod_qadd01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qadd02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qadd03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qadd04 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qadi01 = models.IntegerField(null=True, blank=True)
    sod_qadi02 = models.IntegerField(null=True, blank=True)
    sod_qadl01 = models.BooleanField(null=True, blank=True)
    sod_qadl02 = models.BooleanField(null=True, blank=True)
    sod_qadl03 = models.BooleanField(null=True, blank=True)
    sod_qty_all = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_cons = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_exch = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_inv = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_item = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_ivcd = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_ord = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_pend = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_per = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_pick = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_qote = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_ret = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_qty_ship = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_raw_days = models.IntegerField(null=True, blank=True)
    sod_rbkt_days = models.IntegerField(null=True, blank=True)
    sod_rbkt_mths = models.IntegerField(null=True, blank=True)
    sod_rbkt_weeks = models.IntegerField(null=True, blank=True)
    sod_ref = models.CharField(max_length=50, null=True, blank=True)
    sod_req_date = models.DateField(null=True, blank=True)
    sod_rlse_nbr = models.CharField(max_length=50, null=True, blank=True)
    sod_sad_line = models.IntegerField(null=True, blank=True)
    sod_sched = models.BooleanField(null=True, blank=True)
    sod_sched_chgd = models.BooleanField(null=True, blank=True)
    sod_sch_mrp = models.BooleanField(null=True, blank=True)
    sod_site = models.CharField(max_length=100, null=True, blank=True)
    sod_sob_std = models.BooleanField(null=True, blank=True)
    sod_std_cost = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_sub = models.CharField(max_length=50, null=True, blank=True)
    sod_taxable = models.BooleanField(null=True, blank=True)
    sod_taxc = models.CharField(max_length=100, null=True, blank=True)
    sod_tax_env = models.CharField(max_length=100, null=True, blank=True)
    sod_tax_in = models.BooleanField(null=True, blank=True)
    sod_tax_max = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_tax_usage = models.CharField(max_length=100, null=True, blank=True)
    sod_trade_sale_po_line = models.IntegerField(null=True, blank=True)
    sod_translt_days = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_translt_hrs = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_um = models.CharField(max_length=100, null=True, blank=True)
    sod_um_conv = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_unadjust_cum_qty = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_upd_isb = models.BooleanField(null=True, blank=True)
    sod_xcomm_pct_1 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    sod_xcomm_pct_2 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    parent = models.ForeignKey(
        'SalesOrder',
        on_delete=models.CASCADE,
        db_column='parent_oid',
        related_name='items',
    )
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_sales_order_items'
        verbose_name = 'QAD Sales Order Item'
        verbose_name_plural = 'QAD Sales Order Items'
        indexes = [
            models.Index(fields=["sod_domain", "sod_nbr", "sod_line"], name='idx_sc_soitem_key'),
        ]

    def __str__(self):
        return str(self.oid_sod_det)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: WorkOrder                                            ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD work order header staging (wo_mstr / oi_wo_ho) ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class WorkOrder(models.Model):
    oid_wo_mstr = models.CharField(max_length=30, primary_key=True)
    wo_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_acct_close = models.BooleanField(null=True, blank=True)
    wo_assay = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_bdn_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_bdn_totx = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_bdn_up = models.BooleanField(null=True, blank=True)
    wo_bdn_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_bo_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_cmtindx = models.IntegerField(null=True, blank=True)
    wo_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_dec03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_dec04 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_domain = models.CharField(max_length=100, null=True, blank=True)
    wo_dte01 = models.DateField(null=True, blank=True)
    wo_due_date = models.DateField(null=True, blank=True)
    wo_due_date_anchor = models.BooleanField(null=True, blank=True)
    wo_duration_buffer = models.CharField(max_length=50, null=True, blank=True)
    wo_flr_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_flr_cc = models.CharField(max_length=50, null=True, blank=True)
    wo_flr_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_gl_bdn = models.BooleanField(null=True, blank=True)
    wo_gl_lbr = models.BooleanField(null=True, blank=True)
    wo_itm_line = models.IntegerField(null=True, blank=True)
    wo_lbr_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_lbr_totx = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_lbr_up = models.BooleanField(null=True, blank=True)
    wo_lbr_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_lead_time = models.IntegerField(null=True, blank=True)
    wo_log01 = models.BooleanField(null=True, blank=True)
    wo_lot = models.CharField(max_length=50, null=True, blank=True)
    wo_lot_next = models.CharField(max_length=100, null=True, blank=True)
    wo_lot_rcpt = models.BooleanField(null=True, blank=True)
    wo_mix_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_mthd_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_mtl_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_mtl_totx = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_mtl_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_mvar_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_mvar_cc = models.CharField(max_length=50, null=True, blank=True)
    wo_mvar_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_mvrr_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_mvrr_cc = models.CharField(max_length=50, null=True, blank=True)
    wo_mvrr_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_myld_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_nbr = models.CharField(max_length=100, null=True, blank=True)
    wo_nbr_lines = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_ord_date = models.DateField(null=True, blank=True)
    wo_order_sheet_printed = models.BooleanField(null=True, blank=True)
    wo_ovh_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_ovh_totx = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_part = models.CharField(max_length=100, null=True, blank=True)
    wo_prod_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qade01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qade02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qade03 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qadi01 = models.IntegerField(null=True, blank=True)
    wo_qadi02 = models.IntegerField(null=True, blank=True)
    wo_qadl01 = models.BooleanField(null=True, blank=True)
    wo_qadl02 = models.BooleanField(null=True, blank=True)
    wo_qadt02 = models.DateField(null=True, blank=True)
    wo_qty_booked = models.CharField(max_length=50, null=True, blank=True)
    wo_qty_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qty_comp = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qty_ord = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_qty_rjct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_queue_eff = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_rate = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_rctstat_active = models.BooleanField(null=True, blank=True)
    wo_rel_date = models.DateField(null=True, blank=True)
    wo_rjct_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_rjct_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_run_size = models.CharField(max_length=50, null=True, blank=True)
    wo_rval_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_selected_for_print = models.BooleanField(null=True, blank=True)
    wo_seq = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_setup_time = models.CharField(max_length=50, null=True, blank=True)
    wo_site = models.CharField(max_length=100, null=True, blank=True)
    wo_status = models.CharField(max_length=100, null=True, blank=True)
    wo_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_sub_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_sub_totx = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_sub_var = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_svar_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_svar_cc = models.CharField(max_length=50, null=True, blank=True)
    wo_svar_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_svrr_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_svrr_cc = models.CharField(max_length=50, null=True, blank=True)
    wo_svrr_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_unit_cost = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_var = models.BooleanField(null=True, blank=True)
    wo_wip_tot = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wo_xvar_acct = models.CharField(max_length=50, null=True, blank=True)
    wo_xvar_cc = models.CharField(max_length=50, null=True, blank=True)
    wo_xvar_sub = models.CharField(max_length=50, null=True, blank=True)
    wo_yield_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_work_orders'
        verbose_name = 'QAD Work Order'
        verbose_name_plural = 'QAD Work Orders'
        indexes = [
            models.Index(fields=["wo_domain", "wo_lot"], name='idx_sc_wo_key'),
        ]

    def __str__(self):
        return str(self.oid_wo_mstr)


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: WorkOrderComponent                                   ║
# ║  Type: Model                                               ║
# ║  Purpose: QAD work order component staging (wod_det)      ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps\supplychain\models\manufacturing_models.py     ║
# ║  Created: Oct/06-2026 by dsuherdi (from QAD schema SQL)    ║
# ║  Updates:                                                  ║
# ╚════════════════════════════════════════════════════════════╝
class WorkOrderComponent(models.Model):
    oid_wod_det = models.CharField(max_length=30, primary_key=True)
    wod_bo_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_bom_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_bom_qty = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_cmtindx = models.IntegerField(null=True, blank=True)
    wod_covered_amt = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_covered_post = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_critical = models.BooleanField(null=True, blank=True)
    wod_dec01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_dec02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_domain = models.CharField(max_length=100, null=True, blank=True)
    wod_exg_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_fcg_index = models.CharField(max_length=50, null=True, blank=True)
    wod_fis_column = models.CharField(max_length=50, null=True, blank=True)
    wod_isb_ref = models.CharField(max_length=50, null=True, blank=True)
    wod_iss_date = models.DateField(null=True, blank=True)
    wod_itm_line = models.IntegerField(null=True, blank=True)
    wod_line_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_list_pr = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_loc = models.CharField(max_length=50, null=True, blank=True)
    wod_log01 = models.BooleanField(null=True, blank=True)
    wod_lot = models.CharField(max_length=50, null=True, blank=True)
    wod_mtl_totx = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_mvrte_accr = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_mvrte_post = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_mvrte_rval = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_mvuse_accr = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_mvuse_post = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_mvuse_rval = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_nbr = models.CharField(max_length=100, null=True, blank=True)
    wod_op = models.IntegerField(null=True, blank=True)
    wod_part = models.CharField(max_length=100, null=True, blank=True)
    wod_price = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qade01 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qade02 = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qadl01 = models.BooleanField(null=True, blank=True)
    wod_qadl02 = models.BooleanField(null=True, blank=True)
    wod_qty_all = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qty_chg = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qty_iss = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qty_pick = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qty_posted = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qty_req = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_qty_ret = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_ret_iss = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_seo_load = models.BooleanField(null=True, blank=True)
    wod_site = models.CharField(max_length=100, null=True, blank=True)
    wod_sod_line = models.IntegerField(null=True, blank=True)
    wod_std_cost = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_tot_std = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    wod_yield_pct = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    parent = models.ForeignKey(
        'WorkOrder',
        on_delete=models.CASCADE,
        db_column='parent_oid',
        related_name='components',
    )
    destination = models.CharField(
        max_length=50,
        choices=QAD_DESTINATION_CHOICES,
        null=True,
        blank=True,
        verbose_name="Destination",
    )
    source_file = models.CharField(max_length=255, null=True, blank=True)
    qad_cat = models.DateTimeField(auto_now_add=True)
    qad_uat = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'supplychain_work_order_components'
        verbose_name = 'QAD Work Order Component'
        verbose_name_plural = 'QAD Work Order Components'
        indexes = [
            models.Index(fields=["wod_domain", "wod_lot", "wod_op", "wod_part"], name='idx_sc_wocomp_key'),
        ]

    def __str__(self):
        return str(self.oid_wod_det)

