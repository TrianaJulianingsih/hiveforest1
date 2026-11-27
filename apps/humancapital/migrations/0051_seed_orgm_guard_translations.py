from django.db import migrations

from apps.base.utils.console_i18n_utils import seed_phrases, unseed_phrases

# Organization Management: delete guards, auto-filled assignment fields, the position's holder highlight
# replacing a position's current holder and keeping related records in step. Existing values are kept.
ENTRIES = [
    ("Current holder", "Pemegang saat ini"),
    ("Currently held by {names}.", "Saat ini dipegang oleh {names}."),
    ("Filled in automatically.", "Diisi otomatis."),
    ("Keep and add another holder", "Pertahankan dan tambah pemegang lain"),
    ("No reporting line", "Tanpa garis pelaporan"),
    ("Previous holders", "Pemegang sebelumnya"),
    ("Replace current holder", "Ganti pemegang saat ini"),
    ("Replaced {names}: their assignment ends on {date}.", "Menggantikan {names}: penugasannya berakhir pada {date}."),
    ("Replacing ends their assignment on {date}.", "Penggantian mengakhiri penugasannya pada {date}."),
    ("This employee still holds a position. End the assignment first.",
     "Karyawan ini masih memegang posisi. Akhiri penugasannya terlebih dahulu."),
    ("This organization still has sub-organizations or positions in use. Move, deactivate or delete them first.",
     "Organisasi ini masih memiliki sub-organisasi atau posisi yang digunakan. Pindahkan, nonaktifkan, atau hapus terlebih dahulu."),
    ("This position still has a holder or positions reporting to it. End the assignment or move those positions first.",
     "Posisi ini masih memiliki pemegang atau posisi yang melapor kepadanya. Akhiri penugasan atau pindahkan posisi tersebut terlebih dahulu."),
    ("Their current positions end today and their login is switched off. History is kept.",
     "Posisinya saat ini berakhir hari ini dan login-nya dinonaktifkan. Riwayat tetap disimpan."),
    ("Their login is switched back on. Assign them to a position again if needed.",
     "Login-nya diaktifkan kembali. Tugaskan kembali ke posisi bila perlu."),
    ("This would place it under itself. Choose a parent outside its own branch.",
     "Ini akan menempatkannya di bawah dirinya sendiri. Pilih induk di luar cabangnya."),

]


def seed(apps, schema_editor):
    seed_phrases(apps, ENTRIES)


def unseed(apps, schema_editor):
    unseed_phrases(apps, ENTRIES)


class Migration(migrations.Migration):

    dependencies = [
        ("humancapital", "0050_recompute_assignment_movement_type"),
        ("base", "0125_seed_console_account_guard"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
