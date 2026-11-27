from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Organization Management: ID translations for the employee track record (movement type, employment status,
# termination) plus labels added to the console after 0045 ran. Existing values are kept.
ENTRIES = [
    ("All employment statuses", "Semua status kepegawaian"),
    ("All movements", "Semua pergerakan"),
    ("Change", "Perubahan"),
    ("Contract", "Kontrak"),
    ("Deceased", "Meninggal dunia"),
    ("Demotion", "Demosi"),
    ("End of contract", "Kontrak berakhir"),
    ("Enter the last working day when the employee is leaving.", "Isi hari kerja terakhir jika karyawan keluar."),
    ("Fired", "Diberhentikan"),
    ("Internship", "Magang"),
    ("Join", "Bergabung"),
    ("Leaving the company?", "Keluar dari perusahaan?"),
    ("Length of service", "Masa kerja"),
    ("Location", "Lokasi"),
    ("Movement", "Pergerakan"),
    ("Movement type", "Jenis pergerakan"),
    ("Mutation", "Mutasi"),
    ("No change", "Tidak ada perubahan"),
    ("No events match your search.", "Tidak ada riwayat yang cocok dengan pencarian Anda."),
    ("No track record yet.", "Belum ada riwayat karier."),
    ("No, still employed", "Tidak, masih bekerja"),
    ("Organization color", "Warna organisasi"),
    ("Outsourced", "Alih daya"),
    ("Permanent", "Tetap"),
    ("Promotion", "Promosi"),
    ("Rejoin", "Bergabung kembali"),
    ("Relocation", "Relokasi"),
    ("Resign", "Mengundurkan diri"),
    ("Retired", "Pensiun"),
    ("Site", "Lokasi"),
    ("Suggested: {type} (first assignment)", "Saran: {type} (penugasan pertama)"),
    ("Suggested: {type}, compared with {position}", "Saran: {type}, dibandingkan dengan {position}"),
    ("Track record", "Riwayat karier"),
    ("View people", "Lihat karyawan"),
    ("View positions", "Lihat posisi"),
    ("month", "bulan"),
    ("months", "bulan"),
    ("year", "tahun"),
    ("years", "tahun"),
]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):

    dependencies = [
        ("humancapital", "0047_backfill_assignment_track_record"),
        ("base", "0124_seed_console_role_apply"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
