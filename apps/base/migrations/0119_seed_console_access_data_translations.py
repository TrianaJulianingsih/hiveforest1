from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Role form > Access Data panel, Role detail > Access tab.
ENTRIES = [
    ("Access Data", "Akses Data"),
    ("Limit which records this role's users see on the pages granted above.", "Batasi data yang dapat dilihat pengguna peran ini pada halaman yang diberikan di atas."),
    ("Grant access to Sales, Customer Relationship or Supply Chain above to set data limits.", "Berikan akses ke Penjualan, Hubungan Pelanggan, atau Rantai Pasok di atas untuk mengatur batasan data."),
    ("Nothing to choose from yet.", "Belum ada pilihan."),
    ("No matches for your search.", "Tidak ada yang cocok dengan pencarian Anda."),
    ("Not set", "Belum diatur"),
    ("Only selected", "Hanya yang dipilih"),
    ("Business", "Bisnis"),
    ("Distributor", "Distributor"),
    ("Branch", "Cabang"),
    ("Applies to: {pages}", "Berlaku untuk: {pages}"),
    ("Hospital Sales dashboard, Selling Out reports and transactions", "Dasbor Penjualan Rumah Sakit, laporan dan transaksi Selling Out"),
    ("Supply Chain orders and branch stock", "Pesanan Rantai Pasok dan stok cabang"),
    ("No data limits set. Users see records based on their own assignment.", "Belum ada batasan data. Pengguna melihat data sesuai penugasan masing-masing."),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):
    dependencies = [
        ("base", "0118_businesspermission"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
