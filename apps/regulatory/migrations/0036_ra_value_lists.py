import apps.regulatory.mixins
import django.db.models.deletion
import django.db.models.functions.comparison
from django.conf import settings
from django.db import migrations, models
from django.utils import timezone
from django.utils.text import slugify

# Text column -> pick list that replaces it
VALUE_FIELDS = [
    ("ProductMaster", "pack_size", "PackSize"),
    ("ProductMaster", "strength", "Strength"),
    ("ProductMaster", "storage_condition", "StorageCondition"),
    ("ProductMaster", "shelf_life", "ShelfLife"),
    ("ProductMaster", "commercial_status", "CommercialStatus"),
    ("Registration", "regulatory_status", "RegulatoryStatus"),
]

# Views that read the text columns; same columns and keys before and after (SharePoint mapping unchanged)
OLD_STRENGTH = """
SELECT md5(v.item) AS hiveforest_key,
    v.item AS title,
    md5(v.item) AS hiveforest_hash
FROM (
    SELECT DISTINCT x.strength AS item
    FROM regulatory_productmaster x
    WHERE x.deleted = false AND coalesce(x.strength, '') <> ''
) v
"""
OLD_PRODUCT_MASTER = """
WITH substance_list AS (
    SELECT l.product_master_id,
        string_agg('ds-' || ds.id::text, ',' ORDER BY ds.id) AS drug_substance_keys,
        string_agg(ds.name, '; ' ORDER BY ds.name) AS drug_substances
    FROM regulatory_productmasterdrugsubstance l
    JOIN regulatory_drugsubstance ds ON ds.id = l.drug_substance_id AND ds.deleted = false
    WHERE l.deleted = false
    GROUP BY l.product_master_id
),
base AS (
    SELECT 'pm-' || pm.id::text AS hiveforest_key,
        coalesce(pm.name, '') AS title,
        coalesce('country-' || pm.country_id::text, '') AS country_key,
        coalesce(c.name, '') AS country,
        coalesce(pr.product_id, '') AS product_code,
        coalesce('producttype-' || pr.product_type_id::text, '') AS product_type_key,
        coalesce('productgroup-' || pr.business_id::text, '') AS product_group_key,
        coalesce('productname-' || pr.product_name_id::text, '') AS product_name_key,
        coalesce(pn.name, pr.name, '') AS product_name,
        coalesce(md5(nullif(pm.strength, '')), '') AS strength_key,
        coalesce(pm.strength, '') AS strength,
        coalesce('dosageform-' || pr.dosage_form_id::text, '') AS dosage_form_key,
        coalesce('route-' || pr.route_of_administration_id::text, '') AS route_key,
        coalesce(s.drug_substance_keys, '') AS drug_substance_keys,
        coalesce(s.drug_substances, '') AS drug_substances,
        coalesce(pm.pack_size, '') AS pack_size,
        coalesce(reg.license_no, '') AS license_no,
        coalesce('maholder-' || reg.ma_holder_id::text, '') AS ma_holder_key,
        pm.initial_approval_date,
        pm.current_approval_date,
        pm.license_validity,
        coalesce(md5(nullif(reg.regulatory_status, '')), '') AS regulatory_status_key,
        coalesce(md5(nullif(pm.storage_condition, '')), '') AS storage_condition_key,
        coalesce('site-' || m.site_id::text, 'company-' || m.company_id::text, '') AS manufacturer_key,
        coalesce(reg.approved_indication, '') AS approved_indication,
        coalesce(md5(nullif(pm.shelf_life, '')), '') AS shelf_life_key,
        coalesce(md5(nullif(pm.commercial_status, '')), '') AS commercial_status_key,
        coalesce(reg.regulatory_status, '') AS regulatory_status,
        coalesce(pm.storage_condition, '') AS storage_condition,
        coalesce(pm.shelf_life, '') AS shelf_life,
        coalesce(pm.commercial_status, '') AS commercial_status,
        coalesce(pr.ra_code, '') AS ra_code
    FROM regulatory_productmaster pm
    LEFT JOIN regulatory_registration reg ON reg.id = pm.registration_id AND reg.deleted = false
    LEFT JOIN base_country c ON c.id = pm.country_id
    LEFT JOIN regulatory_product pr ON pr.id = pm.product_id
    LEFT JOIN regulatory_productname pn ON pn.id = pr.product_name_id
    LEFT JOIN regulatory_productmanufacturer m ON m.id = pm.drug_product_manufacturer_id AND m.deleted = false
    LEFT JOIN substance_list s ON s.product_master_id = pm.id
    WHERE pm.deleted = false
)
SELECT b.*,
    md5(concat_ws('|', b.title, b.country_key, b.product_code, b.product_type_key, b.product_group_key,
        b.product_name_key, b.strength_key, b.dosage_form_key, b.route_key, b.drug_substance_keys, b.pack_size,
        b.license_no, b.ma_holder_key, coalesce(b.initial_approval_date::text, ''),
        coalesce(b.current_approval_date::text, ''), coalesce(b.license_validity::text, ''),
        b.regulatory_status_key, b.storage_condition_key, b.manufacturer_key, b.approved_indication,
        b.shelf_life_key, b.commercial_status_key, b.ra_code)) AS hiveforest_hash
FROM base b
"""
STRENGTH = """
SELECT md5(st.name) AS hiveforest_key,
    st.name AS title,
    md5(st.name) AS hiveforest_hash
FROM regulatory_strength st
WHERE st.deleted = false AND st.name <> ''
"""
PRODUCT_MASTER = """
WITH substance_list AS (
    SELECT l.product_master_id,
        string_agg('ds-' || ds.id::text, ',' ORDER BY ds.id) AS drug_substance_keys,
        string_agg(ds.name, '; ' ORDER BY ds.name) AS drug_substances
    FROM regulatory_productmasterdrugsubstance l
    JOIN regulatory_drugsubstance ds ON ds.id = l.drug_substance_id AND ds.deleted = false
    WHERE l.deleted = false
    GROUP BY l.product_master_id
),
base AS (
    SELECT 'pm-' || pm.id::text AS hiveforest_key,
        coalesce(pm.name, '') AS title,
        coalesce('country-' || pm.country_id::text, '') AS country_key,
        coalesce(c.name, '') AS country,
        coalesce(pr.product_id, '') AS product_code,
        coalesce('producttype-' || pr.product_type_id::text, '') AS product_type_key,
        coalesce('productgroup-' || pr.business_id::text, '') AS product_group_key,
        coalesce('productname-' || pr.product_name_id::text, '') AS product_name_key,
        coalesce(pn.name, pr.name, '') AS product_name,
        coalesce(md5(nullif(st.name, '')), '') AS strength_key,
        coalesce(st.name, '') AS strength,
        coalesce('dosageform-' || pr.dosage_form_id::text, '') AS dosage_form_key,
        coalesce('route-' || pr.route_of_administration_id::text, '') AS route_key,
        coalesce(s.drug_substance_keys, '') AS drug_substance_keys,
        coalesce(s.drug_substances, '') AS drug_substances,
        coalesce(ps.name, '') AS pack_size,
        coalesce(reg.license_no, '') AS license_no,
        coalesce('maholder-' || reg.ma_holder_id::text, '') AS ma_holder_key,
        pm.initial_approval_date,
        pm.current_approval_date,
        pm.license_validity,
        coalesce(md5(nullif(rs.name, '')), '') AS regulatory_status_key,
        coalesce(md5(nullif(sc.name, '')), '') AS storage_condition_key,
        coalesce('site-' || m.site_id::text, 'company-' || m.company_id::text, '') AS manufacturer_key,
        coalesce(reg.approved_indication, '') AS approved_indication,
        coalesce(md5(nullif(sl.name, '')), '') AS shelf_life_key,
        coalesce(md5(nullif(cs.name, '')), '') AS commercial_status_key,
        coalesce(rs.name, '') AS regulatory_status,
        coalesce(sc.name, '') AS storage_condition,
        coalesce(sl.name, '') AS shelf_life,
        coalesce(cs.name, '') AS commercial_status,
        coalesce(pr.ra_code, '') AS ra_code
    FROM regulatory_productmaster pm
    LEFT JOIN regulatory_registration reg ON reg.id = pm.registration_id AND reg.deleted = false
    LEFT JOIN base_country c ON c.id = pm.country_id
    LEFT JOIN regulatory_product pr ON pr.id = pm.product_id
    LEFT JOIN regulatory_productname pn ON pn.id = pr.product_name_id
    LEFT JOIN regulatory_productmanufacturer m ON m.id = pm.drug_product_manufacturer_id AND m.deleted = false
    LEFT JOIN substance_list s ON s.product_master_id = pm.id
    LEFT JOIN regulatory_strength st ON st.id = pm.strength_id
    LEFT JOIN regulatory_packsize ps ON ps.id = pm.pack_size_id
    LEFT JOIN regulatory_storagecondition sc ON sc.id = pm.storage_condition_id
    LEFT JOIN regulatory_shelflife sl ON sl.id = pm.shelf_life_id
    LEFT JOIN regulatory_commercialstatus cs ON cs.id = pm.commercial_status_id
    LEFT JOIN regulatory_regulatorystatus rs ON rs.id = reg.regulatory_status_id
    WHERE pm.deleted = false
)
SELECT b.*,
    md5(concat_ws('|', b.title, b.country_key, b.product_code, b.product_type_key, b.product_group_key,
        b.product_name_key, b.strength_key, b.dosage_form_key, b.route_key, b.drug_substance_keys, b.pack_size,
        b.license_no, b.ma_holder_key, coalesce(b.initial_approval_date::text, ''),
        coalesce(b.current_approval_date::text, ''), coalesce(b.license_validity::text, ''),
        b.regulatory_status_key, b.storage_condition_key, b.manufacturer_key, b.approved_indication,
        b.shelf_life_key, b.commercial_status_key, b.ra_code)) AS hiveforest_hash
FROM base b
"""


class SlugMaker:
    # Unique slugs without one query per row (custom save() does not run here)
    def __init__(self, model):
        self.used = set(model.objects.exclude(slug__isnull=True).values_list("slug", flat=True))

    def make(self, text):
        base = slugify(text) or "item"
        slug, counter = base, 1
        while slug in self.used:
            slug = f"{base}-{counter}"
            counter += 1
        self.used.add(slug)
        return slug


def forwards(apps, schema_editor):
    # Checks the new foreign keys now, so the columns can be dropped later in this same migration
    schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    now = timezone.now()
    for model_name, field, value_model in VALUE_FIELDS:
        Model = apps.get_model("regulatory", model_name)
        Value = apps.get_model("regulatory", value_model)
        # Kept as RA typed them (outer spaces aside); look-alikes are merged by RA in the menu
        only_deleted = {}
        for raw, deleted in Model.objects.values_list(field, "deleted").distinct():
            text = (raw or "").strip()
            if text:
                only_deleted[text] = only_deleted.get(text, True) and deleted
        slugs = SlugMaker(Value)
        items = {
            text: Value(name=text, slug=slugs.make(text), status=1, deleted=gone, dat=now if gone else None)
            for text, gone in sorted(only_deleted.items())
        }
        Value.objects.bulk_create(items.values())
        for raw in set(Model.objects.values_list(field, flat=True)):
            text = (raw or "").strip()
            if text:
                Model.objects.filter(**{field: raw}).update(**{f"{field}_ref": items[text]})
        print(f"\n  {value_model}: {sum(not gone for gone in only_deleted.values())} active, {sum(only_deleted.values())} only on deleted rows", end="")
    schema_editor.execute("SET CONSTRAINTS ALL DEFERRED")


def backwards(apps, schema_editor):
    schema_editor.execute("SET CONSTRAINTS ALL IMMEDIATE")
    for model_name, field, _ in VALUE_FIELDS:
        Model = apps.get_model("regulatory", model_name)
        for pk, text in Model.objects.exclude(**{f"{field}_ref": None}).values_list("pk", f"{field}_ref__name"):
            Model.objects.filter(pk=pk).update(**{field: text})
    schema_editor.execute("SET CONSTRAINTS ALL DEFERRED")


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0001_initial'),
        ('regulatory', '0035_ra_site_substance_without_code'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.RunSQL(
            sql=["DROP VIEW IF EXISTS regulatory_sp_product_master", "DROP VIEW IF EXISTS regulatory_sp_strength"],
            reverse_sql=[f"CREATE VIEW regulatory_sp_strength AS {OLD_STRENGTH}", f"CREATE VIEW regulatory_sp_product_master AS {OLD_PRODUCT_MASTER}"],
        ),
        migrations.CreateModel(
            name='CommercialStatus',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(blank=True, default='', max_length=255, null=True, verbose_name='Description')),
                ('remark', models.CharField(blank=True, max_length=255, null=True, verbose_name='Remark')),
                ('status', models.IntegerField(choices=[(1, 'Active'), (0, 'Inactive')], default=1, verbose_name='Status')),
                ('slug', models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name='Slug')),
                ('cat', models.DateTimeField(auto_now_add=True, verbose_name='Created at')),
                ('uat', models.DateTimeField(blank=True, null=True, verbose_name='Updated at')),
                ('dat', models.DateTimeField(blank=True, null=True, verbose_name='Deleted at')),
                ('deleted', models.BooleanField(default=False)),
                ('name', models.CharField(blank=True, default='', max_length=255, verbose_name='Name')),
            ],
            options={
                'verbose_name': 'Commercial Status',
                'verbose_name_plural': 'Commercial Statuses',
                'ordering': ('name',),
                'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')],
            },
            bases=(apps.regulatory.mixins.RegulatoryLogMixin, models.Model),
        ),
        migrations.CreateModel(
            name='PackSize',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(blank=True, default='', max_length=255, null=True, verbose_name='Description')),
                ('remark', models.CharField(blank=True, max_length=255, null=True, verbose_name='Remark')),
                ('status', models.IntegerField(choices=[(1, 'Active'), (0, 'Inactive')], default=1, verbose_name='Status')),
                ('slug', models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name='Slug')),
                ('cat', models.DateTimeField(auto_now_add=True, verbose_name='Created at')),
                ('uat', models.DateTimeField(blank=True, null=True, verbose_name='Updated at')),
                ('dat', models.DateTimeField(blank=True, null=True, verbose_name='Deleted at')),
                ('deleted', models.BooleanField(default=False)),
                ('name', models.CharField(blank=True, default='', max_length=255, verbose_name='Name')),
            ],
            options={
                'verbose_name': 'Pack Size',
                'verbose_name_plural': 'Pack Sizes',
                'ordering': ('name',),
                'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')],
            },
            bases=(apps.regulatory.mixins.RegulatoryLogMixin, models.Model),
        ),
        migrations.CreateModel(
            name='RegulatoryStatus',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(blank=True, default='', max_length=255, null=True, verbose_name='Description')),
                ('remark', models.CharField(blank=True, max_length=255, null=True, verbose_name='Remark')),
                ('status', models.IntegerField(choices=[(1, 'Active'), (0, 'Inactive')], default=1, verbose_name='Status')),
                ('slug', models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name='Slug')),
                ('cat', models.DateTimeField(auto_now_add=True, verbose_name='Created at')),
                ('uat', models.DateTimeField(blank=True, null=True, verbose_name='Updated at')),
                ('dat', models.DateTimeField(blank=True, null=True, verbose_name='Deleted at')),
                ('deleted', models.BooleanField(default=False)),
                ('name', models.CharField(blank=True, default='', max_length=255, verbose_name='Name')),
            ],
            options={
                'verbose_name': 'Regulatory Status',
                'verbose_name_plural': 'Regulatory Statuses',
                'ordering': ('name',),
                'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')],
            },
            bases=(apps.regulatory.mixins.RegulatoryLogMixin, models.Model),
        ),
        migrations.CreateModel(
            name='ShelfLife',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(blank=True, default='', max_length=255, null=True, verbose_name='Description')),
                ('remark', models.CharField(blank=True, max_length=255, null=True, verbose_name='Remark')),
                ('status', models.IntegerField(choices=[(1, 'Active'), (0, 'Inactive')], default=1, verbose_name='Status')),
                ('slug', models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name='Slug')),
                ('cat', models.DateTimeField(auto_now_add=True, verbose_name='Created at')),
                ('uat', models.DateTimeField(blank=True, null=True, verbose_name='Updated at')),
                ('dat', models.DateTimeField(blank=True, null=True, verbose_name='Deleted at')),
                ('deleted', models.BooleanField(default=False)),
                ('name', models.CharField(blank=True, default='', max_length=255, verbose_name='Name')),
            ],
            options={
                'verbose_name': 'Shelf Life',
                'verbose_name_plural': 'Shelf Lives',
                'ordering': ('name',),
                'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')],
            },
            bases=(apps.regulatory.mixins.RegulatoryLogMixin, models.Model),
        ),
        migrations.CreateModel(
            name='StorageCondition',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(blank=True, default='', max_length=255, null=True, verbose_name='Description')),
                ('remark', models.CharField(blank=True, max_length=255, null=True, verbose_name='Remark')),
                ('status', models.IntegerField(choices=[(1, 'Active'), (0, 'Inactive')], default=1, verbose_name='Status')),
                ('slug', models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name='Slug')),
                ('cat', models.DateTimeField(auto_now_add=True, verbose_name='Created at')),
                ('uat', models.DateTimeField(blank=True, null=True, verbose_name='Updated at')),
                ('dat', models.DateTimeField(blank=True, null=True, verbose_name='Deleted at')),
                ('deleted', models.BooleanField(default=False)),
                ('name', models.CharField(blank=True, default='', max_length=255, verbose_name='Name')),
            ],
            options={
                'verbose_name': 'Storage Condition',
                'verbose_name_plural': 'Storage Conditions',
                'ordering': ('name',),
                'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')],
            },
            bases=(apps.regulatory.mixins.RegulatoryLogMixin, models.Model),
        ),
        migrations.CreateModel(
            name='Strength',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('description', models.CharField(blank=True, default='', max_length=255, null=True, verbose_name='Description')),
                ('remark', models.CharField(blank=True, max_length=255, null=True, verbose_name='Remark')),
                ('status', models.IntegerField(choices=[(1, 'Active'), (0, 'Inactive')], default=1, verbose_name='Status')),
                ('slug', models.SlugField(blank=True, default=None, max_length=255, null=True, unique=True, verbose_name='Slug')),
                ('cat', models.DateTimeField(auto_now_add=True, verbose_name='Created at')),
                ('uat', models.DateTimeField(blank=True, null=True, verbose_name='Updated at')),
                ('dat', models.DateTimeField(blank=True, null=True, verbose_name='Deleted at')),
                ('deleted', models.BooleanField(default=False)),
                ('name', models.CharField(blank=True, default='', max_length=255, verbose_name='Name')),
            ],
            options={
                'verbose_name': 'Strength',
                'verbose_name_plural': 'Strengths',
                'ordering': ('name',),
                'permissions': [('soft_delete', 'Can delete items'), ('soft_restore', 'Can restore deleted items')],
            },
            bases=(apps.regulatory.mixins.RegulatoryLogMixin, models.Model),
        ),
        migrations.RemoveConstraint(
            model_name='productmaster',
            name='ra_productmaster_key_active_uniq',
        ),
        migrations.AddField(
            model_name='commercialstatus',
            name='cby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='Created by'),
        ),
        migrations.AddField(
            model_name='commercialstatus',
            name='dby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_deleted', to=settings.AUTH_USER_MODEL, verbose_name='Deleted by'),
        ),
        migrations.AddField(
            model_name='commercialstatus',
            name='uby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_updated', to=settings.AUTH_USER_MODEL, verbose_name='Updated by'),
        ),
        migrations.AddField(
            model_name='packsize',
            name='cby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='Created by'),
        ),
        migrations.AddField(
            model_name='packsize',
            name='dby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_deleted', to=settings.AUTH_USER_MODEL, verbose_name='Deleted by'),
        ),
        migrations.AddField(
            model_name='packsize',
            name='uby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_updated', to=settings.AUTH_USER_MODEL, verbose_name='Updated by'),
        ),
        migrations.AddField(
            model_name='regulatorystatus',
            name='cby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='Created by'),
        ),
        migrations.AddField(
            model_name='regulatorystatus',
            name='dby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_deleted', to=settings.AUTH_USER_MODEL, verbose_name='Deleted by'),
        ),
        migrations.AddField(
            model_name='regulatorystatus',
            name='uby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_updated', to=settings.AUTH_USER_MODEL, verbose_name='Updated by'),
        ),
        migrations.AddField(
            model_name='shelflife',
            name='cby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='Created by'),
        ),
        migrations.AddField(
            model_name='shelflife',
            name='dby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_deleted', to=settings.AUTH_USER_MODEL, verbose_name='Deleted by'),
        ),
        migrations.AddField(
            model_name='shelflife',
            name='uby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_updated', to=settings.AUTH_USER_MODEL, verbose_name='Updated by'),
        ),
        migrations.AddField(
            model_name='storagecondition',
            name='cby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='Created by'),
        ),
        migrations.AddField(
            model_name='storagecondition',
            name='dby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_deleted', to=settings.AUTH_USER_MODEL, verbose_name='Deleted by'),
        ),
        migrations.AddField(
            model_name='storagecondition',
            name='uby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_updated', to=settings.AUTH_USER_MODEL, verbose_name='Updated by'),
        ),
        migrations.AddField(
            model_name='strength',
            name='cby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL, verbose_name='Created by'),
        ),
        migrations.AddField(
            model_name='strength',
            name='dby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_deleted', to=settings.AUTH_USER_MODEL, verbose_name='Deleted by'),
        ),
        migrations.AddField(
            model_name='strength',
            name='uby',
            field=models.ForeignKey(blank=True, editable=False, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(class)s_updated', to=settings.AUTH_USER_MODEL, verbose_name='Updated by'),
        ),
        migrations.AddField(
            model_name='productmaster',
            name='commercial_status_ref',
            field=models.ForeignKey(blank=True, default='', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='product_masters', to='regulatory.commercialstatus', verbose_name='Commercial Status'),
        ),
        migrations.AddField(
            model_name='productmaster',
            name='pack_size_ref',
            field=models.ForeignKey(default='', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='product_masters', to='regulatory.packsize', verbose_name='Pack Size'),
        ),
        migrations.AddField(
            model_name='registration',
            name='regulatory_status_ref',
            field=models.ForeignKey(blank=True, default='', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='registrations', to='regulatory.regulatorystatus', verbose_name='Regulatory Status'),
        ),
        migrations.AddField(
            model_name='productmaster',
            name='shelf_life_ref',
            field=models.ForeignKey(blank=True, default='', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='product_masters', to='regulatory.shelflife', verbose_name='Shelf Life'),
        ),
        migrations.AddField(
            model_name='productmaster',
            name='storage_condition_ref',
            field=models.ForeignKey(blank=True, default='', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='product_masters', to='regulatory.storagecondition', verbose_name='Storage condition'),
        ),
        migrations.AddField(
            model_name='productmaster',
            name='strength_ref',
            field=models.ForeignKey(blank=True, default='', null=True, on_delete=django.db.models.deletion.PROTECT, related_name='product_masters', to='regulatory.strength', verbose_name='Strength (Generic)'),
        ),
        migrations.RunPython(forwards, backwards),
        migrations.RemoveField(
            model_name='productmaster',
            name='commercial_status',
        ),
        migrations.RemoveField(
            model_name='productmaster',
            name='pack_size',
        ),
        migrations.RemoveField(
            model_name='registration',
            name='regulatory_status',
        ),
        migrations.RemoveField(
            model_name='productmaster',
            name='shelf_life',
        ),
        migrations.RemoveField(
            model_name='productmaster',
            name='storage_condition',
        ),
        migrations.RemoveField(
            model_name='productmaster',
            name='strength',
        ),
        migrations.RenameField(
            model_name='productmaster',
            old_name='commercial_status_ref',
            new_name='commercial_status',
        ),
        migrations.RenameField(
            model_name='productmaster',
            old_name='pack_size_ref',
            new_name='pack_size',
        ),
        migrations.RenameField(
            model_name='registration',
            old_name='regulatory_status_ref',
            new_name='regulatory_status',
        ),
        migrations.RenameField(
            model_name='productmaster',
            old_name='shelf_life_ref',
            new_name='shelf_life',
        ),
        migrations.RenameField(
            model_name='productmaster',
            old_name='storage_condition_ref',
            new_name='storage_condition',
        ),
        migrations.RenameField(
            model_name='productmaster',
            old_name='strength_ref',
            new_name='strength',
        ),
        migrations.AddConstraint(
            model_name='productmaster',
            constraint=models.UniqueConstraint(models.F('product'), models.F('country'), models.F('pack_size'), django.db.models.functions.comparison.Coalesce('strength', models.Value(0), output_field=models.BigIntegerField()), django.db.models.functions.comparison.Coalesce('drug_product_manufacturer', models.Value(0), output_field=models.BigIntegerField()), condition=models.Q(('deleted', False)), name='ra_productmaster_key_active_uniq'),
        ),
        migrations.RunSQL(
            sql=[f"CREATE VIEW regulatory_sp_strength AS {STRENGTH}", f"CREATE VIEW regulatory_sp_product_master AS {PRODUCT_MASTER}"],
            reverse_sql=["DROP VIEW IF EXISTS regulatory_sp_product_master", "DROP VIEW IF EXISTS regulatory_sp_strength"],
        ),
    ]