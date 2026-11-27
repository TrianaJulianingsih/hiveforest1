"""
seed_territory_assignment_translations.py
Seeds TranslationModule / TranslationKey / Translation rows for Territory Assignment.

Usage:
    python manage.py seed_territory_assignment_translations
    python manage.py seed_territory_assignment_translations --force
"""

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.base.models.translation_models import TranslationModule, TranslationKey, Translation
from apps.base.utils.translation_utils import clear_translation_cache


# ╔════════════════════════════════════════════════════════════╗
# ║  Name: seed_territory_assignment_translations              ║
# ║  Type: Management Command                                  ║
# ║  Purpose: Seed DB translations for Territory Assignment    ║
# ╟────────────────────────────────────────────────────────────╢
# ║  Path: apps/sales/management/commands/                     ║
# ║        seed_territory_assignment_translations.py           ║
# ║  Created: Sep/14-2026 by UtandraJ                          ║
# ║  Updated: Sep/14-2026 by UtandraJ                          ║
# ╚════════════════════════════════════════════════════════════╝

# Structure: { key: (value_en, value_id) }
#
# Note on the Indonesian column: "customer", "MedRep", and "territory" stay as
# loanwords because that is what the sales team actually says day to day.
# Translating them ("pelanggan", "perwakilan medis") would read as unfamiliar
# jargon to the people using these pages.

ASSIGNMENT_KEYS = {
    # ── Page heading ─────────────────────────────────────────
    "page_title":             ("Territory Assignment",      "Penugasan Territory"),
    "page_subtitle":          ("Assign customers to the MedReps in your territory.",
                               "Tugaskan customer kepada MedRep di territory Anda."),
    "tab_customer_assignment": ("Customer Assignment", "Penugasan Customer"),
    "tab_product_group_assignment": ("Product Group Assignment", "Penugasan Grup Produk"),
    "btn_summary":            ("Assignment Summary",        "Ringkasan Penugasan"),

    # ── Filter card ──────────────────────────────────────────
    "lbl_filter_card":        ("Matrix Filters",            "Filter Matriks"),
    "lbl_province":           ("Province",                  "Provinsi"),
    "lbl_regency":            ("Regency",                   "Kabupaten/Kota"),
    "lbl_custtype":           ("Customer Type",             "Tipe Customer"),
    "lbl_medreps":            ("MedReps",                   "MedRep"),
    "ph_select_province":     ("Select Province",           "Pilih Provinsi"),
    "ph_select_regency":      ("Select Regency",            "Pilih Kabupaten/Kota"),
    "ph_select_custtype":     ("Select Customer Type",      "Pilih Tipe Customer"),
    "ph_select_medrep":       ("Select MedReps",            "Pilih MedRep"),
    "ph_search_medrep":       ("Search MedRep...",          "Cari MedRep..."),
    "ph_search_customer":     ("Search customer...",        "Cari customer..."),
    "lbl_select_all_medreps": ("Select all MedReps",        "Pilih semua MedRep"),
    "lbl_all_medreps":        ("All MedReps",               "Semua MedRep"),
    "lbl_medreps_selected":   ("MedReps selected",          "MedRep dipilih"),
    "lbl_no_medreps":         ("No MedReps available",      "Tidak ada MedRep tersedia"),
    "btn_show_matrix":        ("Show Matrix",               "Tampilkan Matriks"),
    "btn_reset":              ("Reset",                     "Atur Ulang"),
    "btn_start_assignment":   ("Start Assignment",          "Mulai Penugasan"),
    "btn_confirm_changes":    ("Confirm Changes",           "Konfirmasi Perubahan"),
    "lbl_pending_changes":    ("pending changes",           "perubahan tertunda"),
    "lbl_pending_assign":     ("Assign",                    "Tugaskan"),
    "lbl_pending_unassign":   ("Unassign",                  "Batalkan"),
    "msg_batch_select_changes": ("Select one or more cells first.", "Pilih satu atau beberapa cell terlebih dahulu."),
    "msg_batch_saved":        ("Assignment changes saved.", "Perubahan penugasan berhasil disimpan."),
    "msg_batch_leave":        ("Confirm or cancel the pending changes first.", "Konfirmasi atau batalkan perubahan tertunda terlebih dahulu."),

    # ── Empty / warning states ───────────────────────────────
    "msg_empty_title":        ("Complete the filters to begin",
                               "Lengkapi filter untuk memulai"),
    "msg_empty_hint":         ("Select a Sales Area, Regency, and Customer Type, then click Show Matrix.",
                               "Pilih Area Sales, Kabupaten/Kota, dan Tipe Customer, lalu klik Tampilkan Matriks."),
    "msg_no_medrep_scope":    ("No active MedRep was found in your position scope.",
                               "Tidak ditemukan MedRep aktif dalam cakupan posisi Anda."),
    "msg_no_customers":       ("No customers found for your scope.",
                               "Tidak ada customer dalam cakupan Anda."),
    "msg_too_many_customers": ("Too many customers. Narrow the filters to at most",
                               "Terlalu banyak customer. Persempit filter hingga maksimal"),

    # ── Result card ──────────────────────────────────────────
    "card_title":             ("Sales Territory Assignment", "Penugasan Territory Sales"),
    "meta_customers":         ("customers",                 "customer"),
    "meta_regencies":         ("regencies",                 "kabupaten/kota"),
    "meta_medreps":           ("MedReps",                   "MedRep"),
    "col_customer":           ("Customer",                  "Customer"),
    "col_product_group":      ("Product Group",             "Grup Produk"),
    "lbl_product_group":      ("Product Group",             "Grup Produk"),
    "product_group_card_title": ("Product Group Assignment", "Penugasan Grup Produk"),
    "product_group_modal_title": ("Product Group Assignment", "Penugasan Grup Produk"),
    "meta_product_groups":    ("product groups",            "grup produk"),
    "lbl_bulk_product_groups": ("Assign all compatible product groups to", "Tugaskan semua grup produk yang sesuai kepada"),
    "msg_no_product_groups":  ("No product groups are available for your Business scope.", "Tidak ada grup produk dalam cakupan Business Anda."),
    "msg_product_group_mapping_issue": ("Some MedRep positions are hidden because their Business mapping is missing or ambiguous.", "Beberapa posisi MedRep disembunyikan karena mapping Business belum ada atau ambigu."),
    "msg_product_group_assigned": ("Product group assigned.", "Grup produk telah ditugaskan."),
    "msg_product_group_unassigned": ("Product group unassigned.", "Penugasan grup produk telah dibatalkan."),
    "msg_product_group_no_change": ("No change. This product group is already in that assignment state.", "Tidak ada perubahan. Status penugasan grup produk ini sudah sesuai."),
    "msg_product_group_load_failed": ("Could not load the product groups. Open the tab again to retry.", "Grup produk gagal dimuat. Buka tab ini lagi untuk mencoba ulang."),
    "tab_all":                ("All",                       "Semua"),
    "lbl_no_regency":         ("(No Regency)",              "(Tanpa Kabupaten/Kota)"),

    # ── Pagination ───────────────────────────────────────────
    "lbl_showing":            ("Showing",                   "Menampilkan"),
    "lbl_of":                 ("of",                        "dari"),
    "lbl_page":               ("Page",                      "Halaman"),
    "btn_previous":           ("Previous",                  "Sebelumnya"),
    "btn_next":               ("Next",                      "Berikutnya"),

    # ── Modal: single assign / unassign ──────────────────────
    "modal_assign_title":     ("Territory Assignment",      "Penugasan Territory"),
    "lbl_customer":           ("Customer",                  "Customer"),
    "lbl_medrep":             ("MedRep",                    "MedRep"),
    "lbl_effective_date":     ("Effective Date",            "Tanggal Efektif"),
    "msg_currently_assigned": ("This customer is currently assigned to this MedRep.",
                               "Customer ini sedang ditugaskan ke MedRep tersebut."),
    "msg_will_assign":        ("Assign this customer to this MedRep.",
                               "Tugaskan customer ini ke MedRep tersebut."),
    "btn_cancel":             ("Cancel",                    "Batal"),
    "btn_assign":             ("Assign",                    "Tugaskan"),
    "btn_unassign":           ("Unassign",                  "Batalkan Penugasan"),
    "btn_saving":             ("Saving...",                 "Menyimpan..."),

    # ── Modal: bulk assign one column ────────────────────────
    "modal_bulk_title":       ("Assign Many at Once",       "Tugaskan Sekaligus"),
    "lbl_bulk_col_action":    ("Assign all currently visible customers to",
                               "Tugaskan semua customer yang terlihat ke"),
    "msg_bulk_hint_prefix":   ("Assigns",                   "Menugaskan"),
    "msg_bulk_hint_suffix":   ("customer(s) currently shown to this MedRep. Customers already assigned to them stay as they are.",
                               "customer yang sedang ditampilkan ke MedRep ini. Customer yang sudah ditugaskan ke MedRep tersebut dibiarkan apa adanya."),
    "btn_assign_all":         ("Assign All",                "Tugaskan Semua"),
    "btn_assigning":          ("Assigning...",              "Menugaskan..."),

    # ── Toast messages ───────────────────────────────────────
    "msg_assigned":           ("Customer assigned.",        "Customer telah ditugaskan."),
    "msg_unassigned":         ("Customer unassigned.",      "Penugasan customer telah dibatalkan."),
    "msg_no_change":          ("No change. This customer is already in that assignment state.",
                               "Tidak ada perubahan. Status penugasan customer ini sudah sesuai."),
    "msg_save_failed":        ("Failed to save.",           "Gagal menyimpan."),
    "msg_bulk_assigned":      ("assigned",                  "ditugaskan"),
    "msg_bulk_skipped":       ("already assigned",          "sudah ditugaskan"),
}

MODULES = (
    {
        "code": "territory_assignment",
        "name": "Territory Assignment",
        "description": "Labels for the Territory Assignment matrix page",
        "keys": ASSIGNMENT_KEYS,
    },
)


class Command(BaseCommand):
    help = "Seed translations for the Territory Assignment page"

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Overwrite existing translation values",
        )

    def handle(self, *args, **options):
        force = options["force"]
        totals = {"keys_new": 0, "keys_upd": 0, "trans_new": 0, "trans_upd": 0}

        # One transaction for the whole run: a half-seeded module would show a
        # mix of real labels and raw key names, which is worse than not having
        # run it at all.
        with transaction.atomic():
            for spec in MODULES:
                self._seed_module(spec, force, totals)

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("  Translation seed complete:"))
        self.stdout.write(f"    Keys    — created: {totals['keys_new']}, updated: {totals['keys_upd']}")
        self.stdout.write(f"    Strings — created: {totals['trans_new']}, updated: {totals['trans_upd']}")
        if not force and not any(totals.values()):
            self.stdout.write(
                self.style.WARNING("  All entries already exist. Use --force to overwrite.")
            )

    def _seed_module(self, spec, force, totals):
        module, created = TranslationModule.objects.get_or_create(
            code=spec["code"],
            defaults={
                "name": spec["name"],
                "description": spec["description"],
                "status": 1,
            },
        )
        if created:
            self.stdout.write(self.style.SUCCESS(f"  [+] Module created : {spec['code']}"))
        else:
            self.stdout.write(f"  [=] Module exists  : {spec['code']}")

        for key_code, (value_en, value_id) in spec["keys"].items():
            trans_key, key_created = TranslationKey.objects.get_or_create(
                module=module,
                key=key_code,
                defaults={
                    "name": key_code,
                    "default_value": value_en,
                    "status": 1,
                },
            )
            if key_created:
                totals["keys_new"] += 1
            elif force and trans_key.default_value != value_en:
                trans_key.default_value = value_en
                trans_key.save(update_fields=["default_value"])
                totals["keys_upd"] += 1

            for language, value in (("en", value_en), ("id", value_id)):
                translation, trans_created = Translation.objects.get_or_create(
                    translation_key=trans_key,
                    language=language,
                    defaults={
                        "value": value,
                        "name": f"{key_code} ({language})",
                        "status": 1,
                    },
                )
                if trans_created:
                    totals["trans_new"] += 1
                elif force and translation.value != value:
                    translation.value = value
                    translation.save(update_fields=["value"])
                    totals["trans_upd"] += 1

        # get_module_translations() caches for an hour, so without this the page
        # keeps serving whatever was cached before the seed ran — which is
        # exactly what made Region Matrix show raw key names.
        clear_translation_cache(spec["code"])
        self.stdout.write(f"  [=] Cache cleared  : {spec['code']} (en, id)")
