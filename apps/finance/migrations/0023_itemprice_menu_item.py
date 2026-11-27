from django.db import migrations

KODE_APLIKASI = "FA"
KODE_MODULE = "FA-Price"
KODE_MENU = "CMS-MENU-FA-IP"
URL_MENU = "/finance/price-module/itemprice"


def tambah_menu(apps, schema_editor):
    """Menu sidebar untuk halaman Item Price di app finance.

    Model historis tidak membawa save() kustom, jadi code/description/slug yang
    biasanya dihitung di ModuleList.save() diisi eksplisit di sini.
    """
    ApplicationList = apps.get_model("cms", "ApplicationList")
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    aplikasi = ApplicationList.objects.filter(code=KODE_APLIKASI).first()
    if aplikasi is None:
        # Application Finance belum ada di environment ini; tidak ada tempat
        # yang benar untuk menaruh menunya, jadi dilewati tanpa error.
        return

    # Module sendiri, bukan menumpang "Finance Dashboard" yang isinya dashboard.
    module, _ = ModuleList.objects.get_or_create(
        code=KODE_MODULE,
        defaults={
            "name": "Price Module",
            "initial": "Price",
            "shortname": "Price",
            "slug": "price-module",
            "description": f"Price Module in {aplikasi.name}",
            "icon": "fas fa-tags module-icon",
            "application": aplikasi,
            "order": 1,
            "status": aplikasi.status,
        },
    )

    MenuItem.objects.get_or_create(
        code=KODE_MENU,
        defaults={
            "initial": "ItemPrice",
            "name": "Item Price",
            "shortname": "Item Price",
            "slug": "item-price",
            "icon": "fas fa-tags menu-icon",
            "url": URL_MENU,
            "order": 0,
            "parent": None,
            "application": aplikasi,
            "module": module,
            "status": aplikasi.status,
        },
    )


def hapus_menu(apps, schema_editor):
    ModuleList = apps.get_model("cms", "ModuleList")
    MenuItem = apps.get_model("cms", "MenuItem")

    MenuItem.objects.filter(code=KODE_MENU).delete()

    # Module hanya dibuang kalau tidak ada menu lain yang memakainya.
    module = ModuleList.objects.filter(code=KODE_MODULE).first()
    if module is not None and not MenuItem.objects.filter(module=module).exists():
        module.delete()


class Migration(migrations.Migration):

    dependencies = [
        ("finance", "0022_merge_20251201_1605"),
        ("cms", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(tambah_menu, hapus_menu),
    ]
