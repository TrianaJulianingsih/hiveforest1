from datetime import date
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils.text import slugify
from apps.base.models.version_models import AppVersion, VersionFeature


class Command(BaseCommand):
    help = "Seed application version history and user-facing features preserving all original historical versions and adding new releases with full English and Indonesian translations"

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Reset all records before re-seeding (default: False, upserts and preserves data)",
        )

    def handle(self, *args, **options):
        reset = options.get("reset", False)

        versions_data = [
            # ═══════════════════════════════════════════════════════════════
            # Historical Versions (1.0 to 2.5)
            # ═══════════════════════════════════════════════════════════════
            {
                "version_number": "1.0",
                "release_date": date(2025, 9, 1),
                "title": "alpha",
                "title_en": "Initial Alpha Release & Core Foundation",
                "title_ind": "Rilis Awal Alpha & Fondasi Sistem Inti",
                "description": (
                    "<p><span><b>Hiveforest</b></span></p>"
                    "<p>Version <strong>v1.0-alpha</strong> is the initial release of the application, providing the core foundation for operational processes, analytics, and cross-functional data management. This release is intended for limited use by early users to validate business workflows, system stability, and the readiness of core modules prior to the full launch.</p>"
                    "<p><strong>Note:</strong> The Soft Launch is conducted to test stability and validate business processes. Feature enhancements and performance optimizations will be implemented in subsequent releases.</p>"
                ),
                "description_en": (
                    "<p><span><b>Hiveforest</b></span></p>"
                    "<p>Version <strong>v1.0-alpha</strong> is the initial release of the application, providing the core foundation for operational processes, analytics, and cross-functional data management. This release is intended for limited use by early users to validate business workflows, system stability, and the readiness of core modules prior to the full launch.</p>"
                    "<p><strong>Note:</strong> The Soft Launch is conducted to test stability and validate business processes. Feature enhancements and performance optimizations will be implemented in subsequent releases.</p>"
                ),
                "description_ind": (
                    "<p><span><b>Hiveforest</b></span></p>"
                    "<p>Versi <strong>v1.0-alpha</strong> merupakan rilis awal aplikasi yang menyediakan fondasi utama untuk proses operasional, analitik, dan manajemen data lintas fungsi. Rilis ini ditujukan untuk penggunaan terbatas guna memvalidasi alur bisnis, stabilitas sistem, dan kesiapan modul inti sebelum peluncuran penuh.</p>"
                    "<p><strong>Catatan:</strong> Peluncuran Terbatas (Soft Launch) dilakukan untuk menguji stabilitas dan memvalidasi proses bisnis. Peningkatan fitur dan optimasi performa akan diterapkan pada rilis-rilis berikutnya.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "SITE ADMINISTRATION Feature",
                        "title_en": "Site Administration Feature",
                        "title_ind": "Fitur Administrasi Situs",
                        "order": 1,
                        "description": (
                            "<p>Used by administrators for system configuration, master data management, and application control.</p>"
                            "<div><i><b>Analytics Application:</b></i></div>"
                            "<ol><li><b>Modules:</b> ITMA Transactions</li><li><b>IQVIA Classifications:</b> ATC1-4 | OTC1-4 | NFC1-3</li><li><b>Companies & Products:</b> Types, Packs, Molecules</li></ol>"
                            "<div><i><b>Base Application & Human Capital:</b></i></div>"
                            "<ol><li><b>Users & Permissions:</b> Roles, Profiles, CMS/SCM permissions</li><li><b>Locations & People:</b> Islands, Provinces, Regencies, People, Contacts</li><li><b>Organizations:</b> Types, Positions, Assignments, Employees</li></ol>"
                            "<div><i><b>Sales & Supply Chain:</b></i></div>"
                            "<ol><li><b>Sales:</b> Raw MUP/RN/LMS/KFTD/IGM/PPI/APL/APP-SO, Selling Out, Territory Management</li><li><b>Supply Chain:</b> Distributors, Branches, Daily Stock, Manufacturing Items & Stock</li></ol>"
                        ),
                        "description_en": (
                            "<p>Used by administrators for system configuration, master data management, and application control.</p>"
                            "<div><i><b>Analytics Application:</b></i></div>"
                            "<ol><li><b>Modules:</b> ITMA Transactions</li><li><b>IQVIA Classifications:</b> ATC1-4 | OTC1-4 | NFC1-3</li><li><b>Companies & Products:</b> Types, Packs, Molecules</li></ol>"
                            "<div><i><b>Base Application & Human Capital:</b></i></div>"
                            "<ol><li><b>Users & Permissions:</b> Roles, Profiles, CMS/SCM permissions</li><li><b>Locations & People:</b> Islands, Provinces, Regencies, People, Contacts</li><li><b>Organizations:</b> Types, Positions, Assignments, Employees</li></ol>"
                            "<div><i><b>Sales & Supply Chain:</b></i></div>"
                            "<ol><li><b>Sales:</b> Raw MUP/RN/LMS/KFTD/IGM/PPI/APL/APP-SO, Selling Out, Territory Management</li><li><b>Supply Chain:</b> Distributors, Branches, Daily Stock, Manufacturing Items & Stock</li></ol>"
                        ),
                        "description_ind": (
                            "<p>Digunakan oleh administrator untuk konfigurasi sistem, pengelolaan data master, dan kontrol aplikasi.</p>"
                            "<div><i><b>Aplikasi Analitik:</b></i></div>"
                            "<ol><li><b>Modul:</b> Transaksi ITMA</li><li><b>Klasifikasi IQVIA:</b> ATC1-4 | OTC1-4 | NFC1-3</li><li><b>Perusahaan & Produk:</b> Tipe, Kemasan, Molekul</li></ol>"
                            "<div><i><b>Aplikasi Dasar & Sumber Daya Manusia:</b></i></div>"
                            "<ol><li><b>Pengguna & Hak Akses:</b> Peran, Profil, Izin CMS/SCM</li><li><b>Lokasi & Personel:</b> Pulau, Provinsi, Kabupaten/Kota, Orang, Kontak</li><li><b>Organisasi:</b> Tipe, Jabatan, Penugasan, Karyawan</li></ol>"
                            "<div><i><b>Penjualan & Rantai Pasok:</b></i></div>"
                            "<ol><li><b>Penjualan:</b> Raw MUP/RN/LMS/KFTD/IGM/PPI/APL/APP-SO, Selling Out, Manajemen Wilayah</li><li><b>Rantai Pasok:</b> Distributor, Cabang, Stok Harian, Item & Stok Manufaktur</li></ol>"
                        ),
                    },
                    {
                        "feature_type": "new",
                        "title": "FRONTEND FEATURES",
                        "title_en": "Frontend Portal Features",
                        "title_ind": "Fitur Tampilan Pengguna (Frontend)",
                        "order": 2,
                        "description": (
                            "<p>Provides the primary interface for operational and managerial users, including: Authentication, Sales & Distribution, Stock & Manufacturing Monitor, Dashboard, Territory & Organization, Human Capital.</p>"
                            "<ul><li><b>Authentication:</b> Login, Logout</li><li><b>Sales & Distribution:</b> Outlet List, Selling Out Sales, E-Catalog, Order Monitor, Delivery Monitor</li><li><b>Stock & Manufacturing:</b> BOM Order/Stock Monitor, Factory Stock Monitor, MUP Stock Expiry</li><li><b>Dashboard:</b> Hospital Dashboard, Doctor Dashboard, KAM Activity, AR Balance</li><li><b>Territory & HC:</b> Territory Management, Employees, Organizations, Positions, Assignments</li></ul>"
                        ),
                        "description_en": (
                            "<p>Provides the primary interface for operational and managerial users, including: Authentication, Sales & Distribution, Stock & Manufacturing Monitor, Dashboard, Territory & Organization, Human Capital.</p>"
                            "<ul><li><b>Authentication:</b> Login, Logout</li><li><b>Sales & Distribution:</b> Outlet List, Selling Out Sales, E-Catalog, Order Monitor, Delivery Monitor</li><li><b>Stock & Manufacturing:</b> BOM Order/Stock Monitor, Factory Stock Monitor, MUP Stock Expiry</li><li><b>Dashboard:</b> Hospital Dashboard, Doctor Dashboard, KAM Activity, AR Balance</li><li><b>Territory & HC:</b> Territory Management, Employees, Organizations, Positions, Assignments</li></ul>"
                        ),
                        "description_ind": (
                            "<p>Menyediakan antarmuka utama bagi pengguna operasional dan manajerial, meliputi: Otentikasi, Penjualan & Distribusi, Pemantauan Stok & Manufaktur, Dashboard, Wilayah & Organisasi, Sumber Daya Manusia.</p>"
                            "<ul><li><b>Otentikasi:</b> Masuk (Login), Keluar (Logout)</li><li><b>Penjualan & Distribusi:</b> Daftar Outlet, Penjualan Selling Out, E-Katalog, Pemantauan Pesanan, Pemantauan Pengiriman</li><li><b>Stok & Manufaktur:</b> Pemantauan Pesanan/Stok BOM, Pemantauan Stok Pabrik, Kadaluarsa Stok MUP</li><li><b>Dashboard:</b> Dashboard Rumah Sakit, Dashboard Dokter, Aktivitas KAM, Saldo Piutang (AR Balance)</li><li><b>Wilayah & HC:</b> Manajemen Wilayah, Karyawan, Organisasi, Jabatan, Penugasan</li></ul>"
                        ),
                    },
                ],
            },
            {
                "version_number": "1.1",
                "release_date": date(2025, 11, 17),
                "title": "alpha",
                "title_en": "Password Security & Policy Enhancements",
                "title_ind": "Peningkatan Keamanan & Kebijakan Kata Sandi",
                "description": (
                    "<p><span><b>Password Management Enhancements</b></span></p>"
                    "<p>This version introduces enhanced password security features to improve account protection and comply with security policies.</p>"
                ),
                "description_en": (
                    "<p><span><b>Password Management Enhancements</b></span></p>"
                    "<p>This version introduces enhanced password security features to improve account protection and comply with security policies.</p>"
                ),
                "description_ind": (
                    "<p><span><b>Penyempurnaan Manajemen Kata Sandi</b></span></p>"
                    "<p>Versi ini memperkenalkan fitur keamanan kata sandi yang ditingkatkan untuk meningkatkan proteksi akun dan mematuhi kebijakan keamanan organisasi.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Forgot Password",
                        "title_en": "Forgot Password Recovery",
                        "title_ind": "Pemulihan Lupa Kata Sandi",
                        "order": 1,
                        "description": "Users can reset their password if they forget it. A password reset URL will be sent to the registered email address after the user submits their email via the Forgot Password menu.",
                        "description_en": "Users can reset their password if they forget it. A password reset URL will be sent to the registered email address after the user submits their email via the Forgot Password menu.",
                        "description_ind": "Pengguna dapat menyetel ulang kata sandi jika lupa. Tautan setel ulang kata sandi akan dikirim ke alamat email terdaftar setelah pengguna mengirimkan email melalui menu Lupa Kata Sandi.",
                    },
                    {
                        "feature_type": "new",
                        "title": "Periodic Password Change",
                        "title_en": "Periodic Password Change Policy",
                        "title_ind": "Kebijakan Perubahan Kata Sandi Berkala",
                        "order": 2,
                        "description": "Users will be forced to change their password when the administrator updates the password change period / last password change policy.",
                        "description_en": "Users will be forced to change their password when the administrator updates the password change period / last password change policy.",
                        "description_ind": "Pengguna akan diwajibkan mengubah kata sandi saat administrator memperbarui periode perubahan kata sandi / kebijakan pembaruan kata sandi terakhir.",
                    },
                    {
                        "feature_type": "new",
                        "title": "Forced Password Change (90-Day Policy)",
                        "title_en": "Forced Password Change (90-Day Policy)",
                        "title_ind": "Wajib Ganti Kata Sandi (Kebijakan 90 Hari)",
                        "order": 3,
                        "description": "To enhance security, users are required to change their password every 90 days from the last password update.",
                        "description_en": "To enhance security, users are required to change their password every 90 days from the last password update.",
                        "description_ind": "Untuk meningkatkan keamanan, pengguna diwajibkan memperbarui kata sandi setiap 90 hari sejak pembaruan kata sandi terakhir.",
                    },
                ],
            },
            {
                "version_number": "1.2",
                "release_date": date(2025, 12, 1),
                "title": "alpha",
                "title_en": "Territory & Region Hierarchy Management",
                "title_ind": "Modul Manajemen Hierarki Wilayah & Region",
                "description": (
                    "<p><span><b>Territory Management Module</b></span></p>"
                    "<p>The Territory Management module empowers users to configure and maintain operational areas, from regions down to areas and individual territories with structured hierarchy management.</p>"
                ),
                "description_en": (
                    "<p><span><b>Territory Management Module</b></span></p>"
                    "<p>The Territory Management module empowers users to configure and maintain operational areas, from regions down to areas and individual territories with structured hierarchy management.</p>"
                ),
                "description_ind": (
                    "<p><span><b>Modul Territory Management</b></span></p>"
                    "<p>Modul Territory Management memberikan kemampuan bagi pengguna untuk melakukan pengaturan dan pemeliharaan wilayah operasional, mulai dari level <em>region</em> hingga <em>area</em> dan <em>territory</em> secara fleksibel dan terstruktur.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Territory Matrix",
                        "title_en": "Territory Matrix Management",
                        "title_ind": "Matriks Pengelolaan Wilayah (Territory)",
                        "order": 1,
                        "description": "<p>Provides a comprehensive view of territories, enabling territory allocation, adjustments, and synchronization with area and region data.</p>",
                        "description_en": "<p>Provides a comprehensive view of territories, enabling territory allocation, adjustments, and synchronization with area and region data.</p>",
                        "description_ind": "<p>Memberikan tampilan lengkap terkait territory, memungkinkan alokasi wilayah, penyesuaian dan sinkronisasi dengan data area dan region.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Region Matrix UI",
                        "title_en": "Region Matrix Interface",
                        "title_ind": "Antarmuka Matriks Region",
                        "order": 2,
                        "description": "<p>Enables users to create, edit, and map different operational regions in an intuitive and structured manner.</p>",
                        "description_en": "<p>Enables users to create, edit, and map different operational regions in an intuitive and structured manner.</p>",
                        "description_ind": "<p>Memungkinkan pengguna untuk membuat, mengedit, dan memetakan berbagai region dengan cara yang mudah dan terstruktur.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Area Matrix UI",
                        "title_en": "Area Matrix Interface",
                        "title_ind": "Antarmuka Matriks Area",
                        "order": 3,
                        "description": "<p>Facilitates area setup within regions, including establishing hierarchies and relationships between operational areas.</p>",
                        "description_en": "<p>Facilitates area setup within regions, including establishing hierarchies and relationships between operational areas.</p>",
                        "description_ind": "<p>Memfasilitasi pengaturan area di dalam region, termasuk penentuan hierarki dan relasi antar wilayah.</p>",
                    },
                ],
            },
            {
                "version_number": "1.3",
                "release_date": date(2025, 12, 15),
                "title": "alpha",
                "title_en": "Analytics Data Models & IQVIA Classification",
                "title_ind": "Pembaruan Data Model Analitik & Klasifikasi IQVIA",
                "description": (
                    "<p><span><b>Analytics Application Data Update</b><br></span></p>"
                    "<p>This release focuses on updating and maintaining core data structures for the <span><b>Analytics Application</b></span>, including ITMA Transactions, IQVIA Classifications, Companies, Products, and Molecules. The update ensures accurate classification, consistent product information, and proper hierarchical relationships across the system.</p>"
                ),
                "description_en": (
                    "<p><span><b>Analytics Application Data Update</b><br></span></p>"
                    "<p>This release focuses on updating and maintaining core data structures for the <span><b>Analytics Application</b></span>, including ITMA Transactions, IQVIA Classifications, Companies, Products, and Molecules. The update ensures accurate classification, consistent product information, and proper hierarchical relationships across the system.</p>"
                ),
                "description_ind": (
                    "<p><span><b>Pembaruan Data Aplikasi Analitik</b><br></span></p>"
                    "<p>Rilis ini berfokus pada pembaruan dan pemeliharaan struktur data inti untuk <span><b>Aplikasi Analitik</b></span>, meliputi Transaksi ITMA, Klasifikasi IQVIA, Perusahaan, Produk, dan Molekul guna memastikan klasifikasi akurat dan hubungan hierarki yang konsisten.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Modules - ITMA Transactions",
                        "title_en": "Modules - ITMA Transactions",
                        "title_ind": "Modul - Transaksi ITMA",
                        "order": 1,
                        "description": "<p>Full update of transaction data for improved analytics accuracy.</p>",
                        "description_en": "<p>Full update of transaction data for improved analytics accuracy.</p>",
                        "description_ind": "<p>Pembaruan menyeluruh data transaksi untuk meningkatkan akurasi analitik.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "IQVIA Classifications",
                        "title_en": "IQVIA Classifications",
                        "title_ind": "Klasifikasi IQVIA",
                        "order": 2,
                        "description": "<p>ATC (ATC1-ATC4), OTC (OTC1-OTC4), and NFC (NFC1-NFC3) classification update.</p>",
                        "description_en": "<p>ATC (ATC1-ATC4), OTC (OTC1-OTC4), and NFC (NFC1-NFC3) classification update.</p>",
                        "description_ind": "<p>Pembaruan klasifikasi ATC (ATC1-ATC4), OTC (OTC1-OTC4), dan NFC (NFC1-NFC3).</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Companies Data",
                        "title_en": "Companies Master Data",
                        "title_ind": "Data Master Perusahaan",
                        "order": 3,
                        "description": "<p>Hierarchical master data update for Company Types, Companies, and Corporations.</p>",
                        "description_en": "<p>Hierarchical master data update for Company Types, Companies, and Corporations.</p>",
                        "description_ind": "<p>Pembaruan data master hierarki untuk Tipe Perusahaan, Perusahaan, dan Korporasi.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Products Data",
                        "title_en": "Products & Packaging Data",
                        "title_ind": "Data Produk & Kemasan",
                        "order": 4,
                        "description": "<p>Products, Packs, Generic Flags, Brand Details, Ethical Status Groups, and Registration Statuses.</p>",
                        "description_en": "<p>Products, Packs, Generic Flags, Brand Details, Ethical Status Groups, and Registration Statuses.</p>",
                        "description_ind": "<p>Produk, Kemasan, Indikator Generik, Detail Merek, Grup Status Etikal, dan Status Registrasi.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Molecules Data",
                        "title_en": "Molecules & Molecule Families",
                        "title_ind": "Data Molekul & Famili Molekul",
                        "order": 5,
                        "description": "<p>Molecules, Molecule Families, and Molecule Sub-Families.</p>",
                        "description_en": "<p>Molecules, Molecule Families, and Molecule Sub-Families.</p>",
                        "description_ind": "<p>Molekul, Famili Molekul, dan Sub-Famili Molekul.</p>",
                    },
                ],
            },
            {
                "version_number": "1.4",
                "release_date": date(2026, 1, 12),
                "title": "alpha",
                "title_en": "Sub-Distributor Network Management",
                "title_ind": "Manajemen Jaringan Sub-Distributor",
                "description": (
                    "<p><span><b>Sub Distributor Module</b></span></p>"
                    "<p>This release introduces the <span><b>Sub Distributor Module</b></span>, enabling users to manage sub distributor data comprehensively. It allows adding new sub distributors, controlling status, searching/filtering, and exporting data for reporting and analytics purposes.</p>"
                ),
                "description_en": (
                    "<p><span><b>Sub Distributor Module</b></span></p>"
                    "<p>This release introduces the <span><b>Sub Distributor Module</b></span>, enabling users to manage sub distributor data comprehensively. It allows adding new sub distributors, controlling status, searching/filtering, and exporting data for reporting and analytics purposes.</p>"
                ),
                "description_ind": (
                    "<p><span><b>Modul Sub Distributor</b></span></p>"
                    "<p>Rilis ini memperkenalkan <span><b>Modul Sub Distributor</b></span> yang memungkinkan pengguna mengelola data sub-distributor secara komprehensif, mulai dari penambahan data baru, kontrol status, pencarian/filter, hingga ekspor data.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "View Sub-Distributor List",
                        "title_en": "View Sub-Distributor List",
                        "title_ind": "Lihat Daftar Sub-Distributor",
                        "order": 1,
                        "description": "<p>Display a complete list of sub distributors with detailed operational information.</p>",
                        "description_en": "<p>Display a complete list of sub distributors with detailed operational information.</p>",
                        "description_ind": "<p>Menampilkan daftar lengkap sub-distributor beserta informasi operasional rincinya.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Add Sub-Distributors",
                        "title_en": "Add New Sub-Distributors",
                        "title_ind": "Tambah Sub-Distributor Baru",
                        "order": 2,
                        "description": "<p>User can add new sub distributors into the system.</p>",
                        "description_en": "<p>User can add new sub distributors into the system.</p>",
                        "description_ind": "<p>Pengguna dapat menambahkan data sub-distributor baru ke dalam sistem.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Enable / Disable Sub-Distributors",
                        "title_en": "Enable / Disable Sub-Distributors",
                        "title_ind": "Aktifkan / Nonaktifkan Sub-Distributor",
                        "order": 3,
                        "description": "<p>Control the active status of sub distributors directly from the list.</p>",
                        "description_en": "<p>Control the active status of sub distributors directly from the list.</p>",
                        "description_ind": "<p>Mengatur status aktif atau nonaktif sub-distributor langsung dari daftar.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Search and Filter Data",
                        "title_en": "Search and Filter Sub-Distributors",
                        "title_ind": "Pencarian dan Filter Sub-Distributor",
                        "order": 4,
                        "description": "<p>Easily find sub distributors based on specific criteria and location parameters.</p>",
                        "description_en": "<p>Easily find sub distributors based on specific criteria and location parameters.</p>",
                        "description_ind": "<p>Kemudahan menemukan sub-distributor berdasarkan kriteria spesifik dan parameter wilayah.</p>",
                    },
                ],
            },
            {
                "version_number": "1.5",
                "release_date": date(2026, 1, 19),
                "title": "alpha",
                "title_en": "Custom Translation System & Multilingual Setup",
                "title_ind": "Sistem Translasi Kustom & Pengaturan Multibahasa",
                "description": (
                    "<p><span><b>Translation Feature</b></span></p>"
                    "<p>This release introduces enhancements to the application's translation system, enabling more flexible and centralized language management.</p>"
                ),
                "description_en": (
                    "<p><span><b>Translation Feature</b></span></p>"
                    "<p>This release introduces enhancements to the application's translation system, enabling more flexible and centralized language management.</p>"
                ),
                "description_ind": (
                    "<p><span><b>Fitur Translasi Bahasa</b></span></p>"
                    "<p>Rilis ini memperkenalkan peningkatan pada sistem penerjemahan aplikasi untuk pengelolaan bahasa yang lebih fleksibel dan terpusat.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Add Custom Translation System",
                        "title_en": "Add Custom Translation System",
                        "title_ind": "Penambahan Sistem Translasi Kustom",
                        "order": 1,
                        "description": "<p>Implemented a custom translation system to manage application texts and labels dynamically.</p>",
                        "description_en": "<p>Implemented a custom translation system to manage application texts and labels dynamically.</p>",
                        "description_ind": "<p>Implementasi sistem terjemahan kustom untuk mengelola teks dan label aplikasi secara dinamis.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Hide Japanese Language",
                        "title_en": "Hide Japanese Language Option",
                        "title_ind": "Sembunyikan Pilihan Bahasa Jepang",
                        "order": 2,
                        "description": "<p>The Japanese language option has been disabled from the available language selections.</p>",
                        "description_en": "<p>The Japanese language option has been disabled from the available language selections.</p>",
                        "description_ind": "<p>Pilihan bahasa Jepang telah dinonaktifkan dari daftar bahasa yang tersedia.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Sub Distributor Module ID & EN Setup from Master Translation",
                        "title_en": "Sub Distributor Module ID & EN Setup from Master Translation",
                        "title_ind": "Pengaturan Translasi Modul Sub Distributor ID & EN dari Master Translasi",
                        "order": 3,
                        "description": "<p>Configured Indonesian and English translations for the Sub Distributor Module via Master Translation.</p>",
                        "description_en": "<p>Configured Indonesian and English translations for the Sub Distributor Module via Master Translation.</p>",
                        "description_ind": "<p>Konfigurasi terjemahan Bahasa Indonesia dan Inggris untuk Modul Sub-Distributor melalui Master Translasi.</p>",
                    },
                ],
            },
            {
                "version_number": "1.6",
                "release_date": date(2026, 2, 2),
                "title": "alpha",
                "title_en": "Version History & Release Notes Engine",
                "title_ind": "Modul Riwayat Versi & Catatan Rilis",
                "description": (
                    "<p><b>Version History Enhancement &amp; Bugfix Release</b></p>"
                    "<ol><li>App Versions | Version Features | View History</li><li>Bug Fixes &amp; Improvements</li></ol>"
                ),
                "description_en": (
                    "<p><b>Version History Enhancement &amp; Bugfix Release</b></p>"
                    "<ol><li>App Versions | Version Features | View History</li><li>Bug Fixes &amp; Improvements</li></ol>"
                ),
                "description_ind": (
                    "<p><b>Penyempurnaan Riwayat Versi &amp; Rilis Perbaikan Bug</b></p>"
                    "<ol><li>Versi Aplikasi | Fitur Versi | Lihat Riwayat</li><li>Perbaikan Bug &amp; Peningkatan Sistem</li></ol>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Added App Version & Feature Management Module",
                        "title_en": "App Version & Feature Management Module",
                        "title_ind": "Modul Manajemen Versi Aplikasi & Fitur",
                        "order": 1,
                        "description": "<p>Admin can create, update, and manage application versions along with their feature details.</p>",
                        "description_en": "<p>Admin can create, update, and manage application versions along with their feature details.</p>",
                        "description_ind": "<p>Admin dapat membuat, memperbarui, dan mengelola versi aplikasi beserta rincian fiturnya.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Added Version History View for Users",
                        "title_en": "Version History User View",
                        "title_ind": "Tampilan Riwayat Versi untuk Pengguna",
                        "order": 2,
                        "description": "<p>Users can now access and review application release notes.</p>",
                        "description_en": "<p>Users can now access and review application release notes.</p>",
                        "description_ind": "<p>Pengguna kini dapat mengakses dan melihat catatan rilis versi aplikasi.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Added Admin Menu Integration",
                        "title_en": "Admin Menu Navigation Integration",
                        "title_ind": "Integrasi Navigasi Menu Admin",
                        "order": 3,
                        "description": "<p>New admin menu entries for App Versions, Version Features, and View History.</p>",
                        "description_en": "<p>New admin menu entries for App Versions, Version Features, and View History.</p>",
                        "description_ind": "<p>Entri menu admin baru untuk Versi Aplikasi, Fitur Versi, dan Lihat Riwayat.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Security & System Stability Fixes",
                        "title_en": "Security & System Stability Fixes",
                        "title_ind": "Perbaikan Keamanan & Stabilitas Sistem",
                        "order": 4,
                        "description": "<ul><li>Disabled debugger on development and production servers to improve security.</li><li>Corrected main application URL configuration.</li><li>Fixed active menu state issue in the admin panel sidebar.</li></ul>",
                        "description_en": "<ul><li>Disabled debugger on development and production servers to improve security.</li><li>Corrected main application URL configuration.</li><li>Fixed active menu state issue in the admin panel sidebar.</li></ul>",
                        "description_ind": "<ul><li>Menonaktifkan debugger pada server pengembangan dan produksi untuk meningkatkan keamanan.</li><li>Memperbaiki konfigurasi URL aplikasi utama.</li><li>Memperbaiki masalah status menu aktif pada sidebar panel admin.</li></ul>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Admin UI Enhancement",
                        "title_en": "Admin UI Consistency Enhancement",
                        "title_ind": "Peningkatan Konsistensi UI Admin",
                        "order": 5,
                        "description": "<ul><li>Improved admin footer layout and UI consistency.</li></ul>",
                        "description_en": "<ul><li>Improved admin footer layout and UI consistency.</li></ul>",
                        "description_ind": "<ul><li>Penyempurnaan tata letak footer admin dan konsistensi antarmuka pengguna.</li></ul>",
                    },
                ],
            },
            {
                "version_number": "1.7",
                "release_date": date(2026, 2, 9),
                "title": "alpha",
                "title_en": "Distributor Daily Stock Calculation Engine",
                "title_ind": "Perbaikan Logika Stok Harian Distributor",
                "description": (
                    "<p><b>Stock Daily Distributor Command Fix</b></p>"
                    "<p>This release focuses on fixing the Stock Daily Distributor command to ensure accurate stock data processing and complete required fields for proper distributor and branch mapping.</p>"
                ),
                "description_en": (
                    "<p><b>Stock Daily Distributor Command Fix</b></p>"
                    "<p>This release focuses on fixing the Stock Daily Distributor command to ensure accurate stock data processing and complete required fields for proper distributor and branch mapping.</p>"
                ),
                "description_ind": (
                    "<p><b>Perbaikan Perintah Stok Harian Distributor</b></p>"
                    "<p>Rilis ini berfokus pada perbaikan perintah Stok Harian Distributor untuk memastikan pemrosesan data stok akurat serta melengkapi pemetaan distributor dan cabang.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "bugfix",
                        "title": "Command Logic and Required Field Fix",
                        "title_en": "Command Logic and Required Field Fix",
                        "title_ind": "Perbaikan Logika Command & Field Wajib",
                        "order": 1,
                        "description": "<ul><li>Fixed bug in the Stock Daily Distributor command.</li><li>Added required fields: <i><b>distributoritem_id</b></i>, <i><b>distributor_id</b></i>, and <i><b>branch_id</b></i>.</li><li>Ensured stock data is correctly mapped per distributor and branch.</li><li>Improved accuracy and stability of stock monitoring processes.</li></ul>",
                        "description_en": "<ul><li>Fixed bug in the Stock Daily Distributor command.</li><li>Added required fields: <i><b>distributoritem_id</b></i>, <i><b>distributor_id</b></i>, and <i><b>branch_id</b></i>.</li><li>Ensured stock data is correctly mapped per distributor and branch.</li><li>Improved accuracy and stability of stock monitoring processes.</li></ul>",
                        "description_ind": "<ul><li>Memperbaiki bug pada perintah Stock Daily Distributor.</li><li>Menambahkan field wajib: <i><b>distributoritem_id</b></i>, <i><b>distributor_id</b></i>, dan <i><b>branch_id</b></i>.</li><li>Memastikan data stok terpetakan dengan benar per distributor dan cabang.</li><li>Meningkatkan akurasi dan stabilitas proses pemantauan stok.</li></ul>",
                    },
                ],
            },
            {
                "version_number": "1.8",
                "release_date": date(2026, 2, 16),
                "title": "alpha",
                "title_en": "Product Classification & Security Hardening",
                "title_ind": "Klasifikasi Produk & Penguatan Keamanan",
                "description": (
                    "<div><p>This version includes improvements to stock monitoring, enhancements to product data structure, and strengthened security and system stability to provide a safer and more reliable user experience.</p></div>"
                ),
                "description_en": (
                    "<div><p>This version includes improvements to stock monitoring, enhancements to product data structure, and strengthened security and system stability to provide a safer and more reliable user experience.</p></div>"
                ),
                "description_ind": (
                    "<div><p>Versi ini mencakup peningkatan pemantauan stok, penyempurnaan struktur data produk, serta penguatan keamanan dan stabilitas sistem untuk pengalaman pengguna yang lebih andal.</p></div>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "bugfix",
                        "title": "Monitoring & Form Input Fix",
                        "title_en": "Monitoring & Form Input Fix",
                        "title_ind": "Perbaikan Pemantauan & Input Form",
                        "order": 1,
                        "description": "<ol><li>Fixed data monitoring issue in the Stock Daily Distributor module.</li><li>Improved add/edit form functionality for accurate data processing.</li><li>Enhanced stock data stability and consistency.</li></ol>",
                        "description_en": "<ol><li>Fixed data monitoring issue in the Stock Daily Distributor module.</li><li>Improved add/edit form functionality for accurate data processing.</li><li>Enhanced stock data stability and consistency.</li></ol>",
                        "description_ind": "<ol><li>Memperbaiki kendala pemantauan data pada modul Stok Harian Distributor.</li><li>Meningkatkan fungsionalitas formulir tambah/ubah untuk pemrosesan data yang akurat.</li><li>Meningkatkan stabilitas dan konsistensi data stok.</li></ol>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Product Data Relationship Enhancement",
                        "title_en": "Product Data Relationship Enhancement",
                        "title_ind": "Peningkatan Relasi Data Produk",
                        "order": 2,
                        "description": "<ol><li>Added relationship between Generic Flag and Brand Detail.</li><li>Improved product classification and data consistency.</li></ol>",
                        "description_en": "<ol><li>Added relationship between Generic Flag and Brand Detail.</li><li>Improved product classification and data consistency.</li></ol>",
                        "description_ind": "<ol><li>Menambahkan relasi antara Indikator Generik dan Detail Merek.</li><li>Meningkatkan klasifikasi produk dan konsistensi data.</li></ol>",
                    },
                    {
                        "feature_type": "security",
                        "title": "Security & Stability Enhancement",
                        "title_en": "Security & Stability Enhancement",
                        "title_ind": "Peningkatan Keamanan & Stabilitas",
                        "order": 3,
                        "description": "<ol><li>Enforced secure system access.</li><li>Strengthened login and session protection.</li><li>Applied password expiration policy.</li><li>Improved overall system stability and navigation behavior.</li></ol>",
                        "description_en": "<ol><li>Enforced secure system access.</li><li>Strengthened login and session protection.</li><li>Applied password expiration policy.</li><li>Improved overall system stability and navigation behavior.</li></ol>",
                        "description_ind": "<ol><li>Menegakkan akses sistem yang aman.</li><li>Memperkuat perlindungan sesi login.</li><li>Menerapkan kebijakan kedaluwarsa kata sandi.</li><li>Meningkatkan stabilitas sistem dan alur navigasi secara keseluruhan.</li></ol>",
                    },
                ],
            },
            {
                "version_number": "1.8.1",
                "release_date": date(2026, 3, 2),
                "title": "alpha",
                "title_en": "Organization Type Form & Editor Refinements",
                "title_ind": "Penyempurnaan Formulir Tipe Organisasi & Editor",
                "description": "<p>Refined organization type forms and streamlined text editor integrations.</p>",
                "description_en": "<p>Refined organization type forms and streamlined text editor integrations.</p>",
                "description_ind": "<p>Penyesuaian formulir tipe organisasi dan penyederhanaan integrasi editor teks.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Organization Type Form Enhancement & Editor Adjustment",
                        "title_en": "Organization Type Form Enhancement & Editor Adjustment",
                        "title_ind": "Penyempurnaan Formulir Tipe Organisasi & Penyesuaian Editor",
                        "order": 0,
                        "description": "<ol><li>Summernote editor has been hidden on pages where rich text input is not required.</li><li>The add and edit forms for Organization Type have been completed to ensure more consistent data input.</li><li>Improved form usability and layout clarity.</li></ol>",
                        "description_en": "<ol><li>Summernote editor has been hidden on pages where rich text input is not required.</li><li>The add and edit forms for Organization Type have been completed to ensure more consistent data input.</li><li>Improved form usability and layout clarity.</li></ol>",
                        "description_ind": "<ol><li>Editor Summernote dinonaktifkan pada halaman yang tidak memerlukan input teks kaya.</li><li>Formulir tambah dan edit Tipe Organisasi dilengkapi untuk memastikan konsistensi input data.</li><li>Peningkatan kejelasan tata letak dan kemudahan penggunaan formulir.</li></ol>",
                    },
                ],
            },
            {
                "version_number": "1.8.2",
                "release_date": date(2026, 3, 13),
                "title": "alpha",
                "title_en": "Session Expiry & Cookie Security",
                "title_ind": "Peningkatan Keamanan Sesi & Proteksi Cookie",
                "description": "<p>Enhanced user login session protection and secure HttpOnly cookie settings.</p>",
                "description_en": "<p>Enhanced user login session protection and secure HttpOnly cookie settings.</p>",
                "description_ind": "<p>Peningkatan keamanan sesi login pengguna dan konfigurasi cookie HttpOnly.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "security",
                        "title": "Session Security Enhancement",
                        "title_en": "Session Security & Timeout Policy",
                        "title_ind": "Peningkatan Keamanan Sesi & Batas Waktu",
                        "order": 0,
                        "description": "<ol><li>Login session duration is now limited to 1 hour for improved security.</li><li>Session cookies are now protected from browser script access.</li></ol><p>These changes reduce the risk of session misuse and improve account protection.</p>",
                        "description_en": "<ol><li>Login session duration is now limited to 1 hour for improved security.</li><li>Session cookies are now protected from browser script access.</li></ol><p>These changes reduce the risk of session misuse and improve account protection.</p>",
                        "description_ind": "<ol><li>Durasi sesi login dibatasi hingga 1 jam untuk meningkatkan keamanan.</li><li>Cookie sesi dilindungi dari akses skrip browser (HttpOnly).</li></ol><p>Perubahan ini mengurangi risiko penyalahgunaan sesi dan meningkatkan proteksi akun.</p>",
                    },
                ],
            },
            {
                "version_number": "1.8.3",
                "release_date": date(2026, 3, 27),
                "title": "alpha",
                "title_en": "Standardized Table Sorting by Code",
                "title_ind": "Standardisasi Pengurutan Tabel Berdasarkan Kode",
                "description": "<p>Standardized default sorting behavior across data tables.</p>",
                "description_en": "<p>Standardized default sorting behavior across data tables.</p>",
                "description_ind": "<p>Standardisasi default sorting tabel data.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Default Table Sorting Adjustment",
                        "title_en": "Default Table Sorting by Code",
                        "title_ind": "Penyesuaian Pengurutan Tabel Default",
                        "order": 0,
                        "description": "<ol><li>Table data is now sorted by the Code column by default.</li><li>Improves data consistency and readability.</li><li>Makes it easier to browse and locate records.</li></ol>",
                        "description_en": "<ol><li>Table data is now sorted by the Code column by default.</li><li>Improves data consistency and readability.</li><li>Makes it easier to browse and locate records.</li></ol>",
                        "description_ind": "<ol><li>Data tabel kini diurutkan berdasarkan kolom Kode secara default.</li><li>Meningkatkan konsistensi dan kemudahan pembacaan data.</li><li>Mempermudah penelusuran dan pencarian data.</li></ol>",
                    },
                ],
            },
            {
                "version_number": "1.8.4",
                "release_date": date(2026, 4, 2),
                "title": "alpha",
                "title_en": "DataTable Initialization & Stability Fix",
                "title_ind": "Perbaikan Inisialisasi DataTable Menu Posisi",
                "description": "<p>Resolved initial loading errors on the Position table view.</p>",
                "description_en": "<p>Resolved initial loading errors on the Position table view.</p>",
                "description_ind": "<p>Perbaikan inisialisasi DataTable pada halaman Posisi.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "bugfix",
                        "title": "Fix DataTable Initial Load Issue on Position Menu",
                        "title_en": "Fix DataTable Initial Load Issue on Position Menu",
                        "title_ind": "Perbaikan Inisialisasi DataTable pada Menu Posisi",
                        "order": 0,
                        "description": "<ol><li>Resolved error occurring on first access to the Position page.</li><li>Data table now loads correctly on initial page load.</li><li>Improved stability and consistency of data display.</li></ol>",
                        "description_en": "<ol><li>Resolved error occurring on first access to the Position page.</li><li>Data table now loads correctly on initial page load.</li><li>Improved stability and consistency of data display.</li></ol>",
                        "description_ind": "<ol><li>Menyelesaikan kendala error saat pertama kali mengakses halaman Posisi.</li><li>Tabel data kini termuat dengan benar pada saat halaman pertama kali dibuka.</li><li>Meningkatkan stabilitas dan konsistensi tampilan data.</li></ol>",
                    },
                ],
            },
            {
                "version_number": "1.9",
                "release_date": date(2026, 4, 7),
                "title": "alpha",
                "title_en": "Raw APL-SO & MUP Selling-Out Ingestion",
                "title_ind": "Ingesti Data Raw APL-SO & MUP Selling-Out",
                "description": (
                    "<p><b>HF-5 | HF-Sales | Selling Out Module</b></p>"
                    "<ul><li><b>Add Raw APL-SO Menu:</b> This release introduces a new Raw APL-SO menu that allows users to access and monitor APL-SO data directly.</li>"
                    "<li><b>MUP Selling Out Auto Import (Raw MUSO):</b> This release introduces automated import of MUP Selling Out (Raw MUSO) data with scheduled execution and system integration.</li></ul>"
                ),
                "description_en": (
                    "<p><b>HF-5 | HF-Sales | Selling Out Module</b></p>"
                    "<ul><li><b>Add Raw APL-SO Menu:</b> This release introduces a new Raw APL-SO menu that allows users to access and monitor APL-SO data directly.</li>"
                    "<li><b>MUP Selling Out Auto Import (Raw MUSO):</b> This release introduces automated import of MUP Selling Out (Raw MUSO) data with scheduled execution and system integration.</li></ul>"
                ),
                "description_ind": (
                    "<p><b>HF-5 | HF-Sales | Modul Selling Out</b></p>"
                    "<ul><li><b>Penambahan Menu Raw APL-SO:</b> Rilis ini memperkenalkan menu Raw APL-SO baru yang memungkinkan pengguna mengakses dan memantau data penjualan APL secara langsung.</li>"
                    "<li><b>Impor Otomatis MUP Selling Out (Raw MUSO):</b> Memperkenalkan impor otomatis data penjualan MUP dengan eksekusi terjadwal dan integrasi sistem.</li></ul>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Raw APL-SO Menu",
                        "title_en": "Raw APL-SO Monitoring Menu",
                        "title_ind": "Menu Pemantauan Raw APL-SO",
                        "order": 1,
                        "description": "<ol><li>Added Raw APL-SO menu to the application navigation.</li><li>Users can access and view Raw APL-SO data directly.</li><li>Supports monitoring and analysis of APL-SO data.</li><li>Automated data import from external database.</li><li>Scheduled execution every day (08:15).</li><li>Automatic synchronization.</li><li>Logging for monitoring and debugging.</li></ol>",
                        "description_en": "<ol><li>Added Raw APL-SO menu to the application navigation.</li><li>Users can access and view Raw APL-SO data directly.</li><li>Supports monitoring and analysis of APL-SO data.</li><li>Automated data import from external database.</li><li>Scheduled execution every day (08:15).</li><li>Automatic synchronization.</li><li>Logging for monitoring and debugging.</li></ol>",
                        "description_ind": "<ol><li>Menambahkan menu Raw APL-SO pada navigasi aplikasi.</li><li>Pengguna dapat mengakses dan melihat data Raw APL-SO secara langsung.</li><li>Mendukung pemantauan dan analisis data APL-SO.</li><li>Impor data otomatis dari basis data eksternal.</li><li>Eksekusi terjadwal setiap hari (08:15).</li><li>Sinkronisasi otomatis.</li><li>Pencatatan log untuk pemantauan dan penelusuran masalah.</li></ol>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Raw MUSO Auto Import",
                        "title_en": "Raw MUSO Automated Ingestion",
                        "title_ind": "Impor Otomatis Terjadwal Raw MUSO",
                        "order": 2,
                        "description": "<ol><li>Added Raw MUP-SO menu to the application navigation.</li><li>Users can access and view Raw MUP-SO data directly.</li><li>Supports monitoring and analysis of MUP-SO data.</li><li>Automated data import from external MUP database.</li><li>Scheduled execution every 3 hours (07:15 – 22:15).</li><li>Data validation and normalization before saving.</li><li>Prevents duplicate data using unique code mechanism.</li><li>Automatic synchronization.</li><li>Logging for monitoring and debugging.</li></ol>",
                        "description_en": "<ol><li>Added Raw MUP-SO menu to the application navigation.</li><li>Users can access and view Raw MUP-SO data directly.</li><li>Supports monitoring and analysis of MUP-SO data.</li><li>Automated data import from external MUP database.</li><li>Scheduled execution every 3 hours (07:15 – 22:15).</li><li>Data validation and normalization before saving.</li><li>Prevents duplicate data using unique code mechanism.</li><li>Automatic synchronization.</li><li>Logging for monitoring and debugging.</li></ol>",
                        "description_ind": "<ol><li>Menambahkan menu Raw MUP-SO pada navigasi aplikasi.</li><li>Pengguna dapat mengakses dan melihat data Raw MUP-SO secara langsung.</li><li>Mendukung pemantauan dan analisis data MUP-SO.</li><li>Impor data otomatis dari basis data eksternal MUP.</li><li>Eksekusi terjadwal setiap 3 jam (07:15 – 22:15).</li><li>Validasi dan normalisasi data sebelum disimpan.</li><li>Mencegah duplikasi data menggunakan mekanisme kode unik.</li><li>Sinkronisasi otomatis.</li><li>Pencatatan log untuk pemantauan dan debugging.</li></ol>",
                    },
                ],
            },
            {
                "version_number": "1.10",
                "release_date": date(2026, 5, 4),
                "title": "alpha",
                "title_en": "Distributor Daily Stock & BOM Integration",
                "title_ind": "Stok Harian Distributor & Integrasi BOM",
                "description": (
                    "<p><b>Distributor Stock</b><br>"
                    "<span>Introduces the Distributor Stock module (moved from Supply Chain into BOM), giving warehouse and branch-level visibility into distributor stock positions.</span></p>"
                ),
                "description_en": (
                    "<p><b>Distributor Stock</b><br>"
                    "<span>Introduces the Distributor Stock module (moved from Supply Chain into BOM), giving warehouse and branch-level visibility into distributor stock positions.</span></p>"
                ),
                "description_ind": (
                    "<p><b>Stok Distributor</b><br>"
                    "<span>Memperkenalkan modul Stok Distributor yang dipindahkan ke modul BOM untuk visibilitas posisi stok tingkat gudang dan cabang distributor.</span></p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Distributor Stock Module",
                        "title_en": "Distributor Stock Module",
                        "title_ind": "Modul Stok Distributor",
                        "order": 1,
                        "description": "<p>Warehouse Master, Branch Stock Summary, and Stock Daily views for tracking distributor stock positions.</p>",
                        "description_en": "<p>Warehouse Master, Branch Stock Summary, and Stock Daily views for tracking distributor stock positions.</p>",
                        "description_ind": "<p>Master Gudang, Ringkasan Stok Cabang, dan Tampilan Stok Harian untuk memantau posisi stok distributor.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Raw Stock Import Menus",
                        "title_en": "Raw Stock Import Menus",
                        "title_ind": "Menu Impor Stok Mentah",
                        "order": 2,
                        "description": "<p>Added Raw MU-SO and Raw APL-SO menus for importing raw stock data.</p>",
                        "description_en": "<p>Added Raw MU-SO and Raw APL-SO menus for importing raw stock data.</p>",
                        "description_ind": "<p>Menambahkan menu Raw MU-SO dan Raw APL-SO untuk mengimpor data stok mentah.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Aggregated Daily Stock View",
                        "title_en": "Aggregated Daily Stock View",
                        "title_ind": "Tampilan Agregasi Stok Harian",
                        "order": 3,
                        "description": "<p>Added StDistDaily aggregation for a consolidated daily distributor stock view.</p>",
                        "description_en": "<p>Added StDistDaily aggregation for a consolidated daily distributor stock view.</p>",
                        "description_ind": "<p>Menambahkan agregasi StDistDaily untuk tampilan stok distributor harian terkonsolidasi.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Stock Daily Search",
                        "title_en": "Stock Daily Search Filter",
                        "title_ind": "Pencarian Stok Harian",
                        "order": 4,
                        "description": "<p>Added search functionality to the Stock Daily menu.</p>",
                        "description_en": "<p>Added search functionality to the Stock Daily menu.</p>",
                        "description_ind": "<p>Menambahkan fungsi pencarian pada menu Stok Harian.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "UI Consistency Pass",
                        "title_en": "BOM Stock UI Consistency Pass",
                        "title_ind": "Penyelarasan Konsistensi UI Stok BOM",
                        "order": 5,
                        "description": "<p>Improved visual consistency and usability across BOM stock screens.</p>",
                        "description_en": "<p>Improved visual consistency and usability across BOM stock screens.</p>",
                        "description_ind": "<p>Meningkatkan konsistensi visual dan kemudahan penggunaan di seluruh tampilan stok BOM.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Timezone & Branch Mapping Fix",
                        "title_en": "Timezone & Branch Mapping Fix",
                        "title_ind": "Perbaikan Zona Waktu & Pemetaan Cabang",
                        "order": 6,
                        "description": "<p>Corrected timezone handling and branch mapping in stock calculations.</p>",
                        "description_en": "<p>Corrected timezone handling and branch mapping in stock calculations.</p>",
                        "description_ind": "<p>Memperbaiki penanganan zona waktu dan pemetaan cabang pada kalkulasi stok.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Layout Fixes",
                        "title_en": "Sidebar & Layout Fixes",
                        "title_ind": "Perbaikan Tata Letak & Sidebar",
                        "order": 7,
                        "description": "<p>Fixed sidebar z-index overlap and Branch Stock Summary layout issues.</p>",
                        "description_en": "<p>Fixed sidebar z-index overlap and Branch Stock Summary layout issues.</p>",
                        "description_ind": "<p>Memperbaiki overlap z-index sidebar dan masalah tata letak pada Ringkasan Stok Cabang.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Apply & Export Fixes",
                        "title_en": "Apply & Excel Export Fixes",
                        "title_ind": "Perbaikan Fungsi Terapkan & Ekspor Excel",
                        "order": 8,
                        "description": "<p>Fixed the Apply function and Export to Excel function.</p>",
                        "description_en": "<p>Fixed the Apply function and Export to Excel function.</p>",
                        "description_ind": "<p>Memperbaiki fungsi Terapkan filter dan fungsi Ekspor ke Excel.</p>",
                    },
                ],
            },
            {
                "version_number": "1.11",
                "release_date": date(2026, 5, 5),
                "title": "alpha",
                "title_en": "Login & Forgot Password Visual Refresh",
                "title_ind": "Pembaruan Visual Halaman Login & Lupa Kata Sandi",
                "description": (
                    "<p><b>Enhance Log-in and Forgot Password</b></p>"
                    "<p>Refines the login and forgot-password experience, improving usability and visual clarity of the authentication flow.</p>"
                ),
                "description_en": (
                    "<p><b>Enhance Log-in and Forgot Password</b></p>"
                    "<p>Refines the login and forgot-password experience, improving usability and visual clarity of the authentication flow.</p>"
                ),
                "description_ind": (
                    "<p><b>Penyempurnaan Halaman Login dan Lupa Kata Sandi</b></p>"
                    "<p>Memperbarui alur login dan lupa kata sandi untuk kenyamanan dan kejelasan visual otentikasi.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Login & Forgot Password UI Redesign",
                        "title_en": "Login & Forgot Password UI Redesign",
                        "title_ind": "Desain Ulang UI Login & Lupa Kata Sandi",
                        "order": 0,
                        "description": "<p>Redesigned the Login and Forgot Password pages for clarity and visual consistency.</p>",
                        "description_en": "<p>Redesigned the Login and Forgot Password pages for clarity and visual consistency.</p>",
                        "description_ind": "<p>Mendesain ulang halaman Login dan Lupa Kata Sandi untuk kejelasan dan konsistensi visual.</p>",
                    },
                ],
            },
            {
                "version_number": "2.1",
                "release_date": date(2026, 7, 29),
                "title": "alpha",
                "title_en": "Shared Device Login Hardening",
                "title_ind": "Peningkatan Keamanan Perangkat Bersama",
                "description": (
                    "<p><b>Remove Remember Me on Log-in Form</b></p>"
                    "<p>Removes the 'Remember Me' option from the login form to reduce the risk of persistent sessions on shared or unmanaged devices.</p>"
                ),
                "description_en": (
                    "<p><b>Remove Remember Me on Log-in Form</b></p>"
                    "<p>Removes the 'Remember Me' option from the login form to reduce the risk of persistent sessions on shared or unmanaged devices.</p>"
                ),
                "description_ind": (
                    "<p><b>Penghapusan Opsi Ingat Saya pada Form Login</b></p>"
                    "<p>Menghapus pilihan 'Ingat Saya' pada formulir login untuk memitigasi risiko sesi persisten pada perangkat bersama atau tanpa pengawasan.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "security",
                        "title": "Removed Remember Me",
                        "title_en": "Removed Remember Me Checkbox",
                        "title_ind": "Penghapusan Opsi Ingat Saya",
                        "order": 0,
                        "description": "<p>Removed the 'Remember Me' checkbox from the login form to enhance device security.</p>",
                        "description_en": "<p>Removed the 'Remember Me' checkbox from the login form to enhance device security.</p>",
                        "description_ind": "<p>Menghapus kotak centang 'Ingat Saya' dari formulir login untuk meningkatkan keamanan perangkat.</p>",
                    },
                ],
            },
            {
                "version_number": "2.2",
                "release_date": date(2026, 7, 29),
                "title": "alpha",
                "title_en": "Interactive Performance Organogram",
                "title_ind": "Sistem Organogram Interaktif & Manajemen Performa",
                "description": (
                    "<p><b>Performance Management System</b></p>"
                    "<p>Adds an interactive organogram for managing employee positions, assignments, and reporting lines.</p>"
                ),
                "description_en": (
                    "<p><b>Performance Management System</b></p>"
                    "<p>Adds an interactive organogram for managing employee positions, assignments, and reporting lines.</p>"
                ),
                "description_ind": (
                    "<p><b>Sistem Manajemen Performa & Organogram</b></p>"
                    "<p>Menambahkan bagan organogram interaktif untuk mengelola posisi karyawan, penugasan, dan garis pelaporan organisasi.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Interactive Organogram",
                        "title_en": "Interactive Organogram View",
                        "title_ind": "Organogram Interaktif",
                        "order": 1,
                        "description": "<p>Drag-and-drop position assignment with a dedicated swap mode for exchanging positions.</p>",
                        "description_en": "<p>Drag-and-drop position assignment with a dedicated swap mode for exchanging positions.</p>",
                        "description_ind": "<p>Penugasan posisi interaktif drag-and-drop dengan mode tukar posisi khusus.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Employee Search & Quick Rename",
                        "title_en": "Employee Search & Quick Rename",
                        "title_ind": "Pencarian Karyawan & Ubah Nama Cepat",
                        "order": 2,
                        "description": "<p>Search for employees and rename positions directly within the organogram.</p>",
                        "description_en": "<p>Search for employees and rename positions directly within the organogram.</p>",
                        "description_ind": "<p>Pencarian karyawan dan pengubahan nama posisi langsung dari bagan organogram.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Assignment History Tab",
                        "title_en": "Assignment History Tab",
                        "title_ind": "Tab Riwayat Penugasan",
                        "order": 3,
                        "description": "<p>Added a history tab showing tenure per position.</p>",
                        "description_en": "<p>Added a history tab showing tenure per position.</p>",
                        "description_ind": "<p>Menambahkan tab riwayat yang menampilkan masa jabatan per posisi penugasan.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Employment Status Tracking",
                        "title_en": "Employment Status Tracking",
                        "title_ind": "Pelacakan Status Kepegawaian",
                        "order": 4,
                        "description": "<p>Added employment status field to employee records, reflected in the organogram.</p>",
                        "description_en": "<p>Added employment status field to employee records, reflected in the organogram.</p>",
                        "description_ind": "<p>Menambahkan field status kepegawaian pada data karyawan yang ditampilkan pada organogram.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Compact Layout for Large Charts",
                        "title_en": "Compact Layout for Large Org Charts",
                        "title_ind": "Tata Letak Kompak untuk Bagan Besar",
                        "order": 5,
                        "description": "<p>Compact vertical layout and sibling-stacking to keep large org charts readable.</p>",
                        "description_en": "<p>Compact vertical layout and sibling-stacking to keep large org charts readable.</p>",
                        "description_ind": "<p>Tata letak vertikal ringkas dan penumpukan sejajar agar bagan organisasi berukuran besar tetap mudah dibaca.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Navigation Refinements",
                        "title_en": "Zoom & Viewport Navigation Refinements",
                        "title_ind": "Penyempurnaan Navigasi & Zoom",
                        "order": 6,
                        "description": "<p>Improved zoom, viewport, and hover-action behavior for easier navigation.</p>",
                        "description_en": "<p>Improved zoom, viewport, and hover-action behavior for easier navigation.</p>",
                        "description_ind": "<p>Peningkatan fungsi zoom, viewport, dan interaksi hover untuk navigasi yang lebih lancar.</p>",
                    },
                ],
            },
            {
                "version_number": "2.3",
                "release_date": date(2026, 8, 7),
                "title": "alpha",
                "title_en": "Multi-Factor Authentication (MFA) & Entra ID",
                "title_ind": "Otentikasi Multi-Faktor (MFA) & Microsoft Entra ID",
                "description": (
                    "<p><b>MFA Authenticator</b></p>"
                    "<p>Adds multi-factor authentication to strengthen account security.</p>"
                ),
                "description_en": (
                    "<p><b>MFA Authenticator</b></p>"
                    "<p>Adds multi-factor authentication to strengthen account security.</p>"
                ),
                "description_ind": (
                    "<p><b>Otentikasi Dua Faktor (MFA)</b></p>"
                    "<p>Menambahkan otentikasi multi-faktor untuk memperkuat keamanan akun pengguna.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "security",
                        "title": "Microsoft Entra ID Sign-In",
                        "title_en": "Microsoft Entra ID Single Sign-On",
                        "title_ind": "Login Tunggal Microsoft Entra ID",
                        "order": 1,
                        "description": "<p>Added sign-in and authentication management via Microsoft Entra ID (Azure AD).</p>",
                        "description_en": "<p>Added sign-in and authentication management via Microsoft Entra ID (Azure AD).</p>",
                        "description_ind": "<p>Menambahkan integrasi login dan otentikasi menggunakan Microsoft Entra ID (Azure AD).</p>",
                    },
                    {
                        "feature_type": "security",
                        "title": "TOTP Multi-Factor Authentication",
                        "title_en": "TOTP Multi-Factor Authentication",
                        "title_ind": "Otentikasi Multi-Faktor TOTP",
                        "order": 2,
                        "description": "<p>Added authenticator-app (TOTP) based two-factor login verification.</p>",
                        "description_en": "<p>Added authenticator-app (TOTP) based two-factor login verification.</p>",
                        "description_ind": "<p>Menambahkan verifikasi login dua langkah berbasis aplikasi autentikator (TOTP).</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "MFA Screen Refinements",
                        "title_en": "MFA Setup & Verification Screen Refinements",
                        "title_ind": "Penyempurnaan Layar Pengaturan & Verifikasi MFA",
                        "order": 3,
                        "description": "<p>Refined the MFA setup and verification screens.</p>",
                        "description_en": "<p>Refined the MFA setup and verification screens.</p>",
                        "description_ind": "<p>Penyempurnaan tampilan halaman aktivasi dan verifikasi MFA.</p>",
                    },
                ],
            },
            {
                "version_number": "2.4",
                "release_date": date(2026, 8, 10),
                "title": "alpha",
                "title_en": "APP Selling-Out File Import",
                "title_ind": "Impor Berkas Penjualan APP Selling Out",
                "description": (
                    "<p><b>APP Selling out</b></p>"
                    "<p>Adds file-based import of APP selling-out data into the Sales module.</p>"
                ),
                "description_en": (
                    "<p><b>APP Selling out</b></p>"
                    "<p>Adds file-based import of APP selling-out data into the Sales module.</p>"
                ),
                "description_ind": (
                    "<p><b>Impor Berkas APP Selling Out</b></p>"
                    "<p>Menambahkan fitur impor berkas data penjualan APP ke dalam modul Sales.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "APP Selling Out File Import",
                        "title_en": "APP Selling-Out Data File Import",
                        "title_ind": "Impor Berkas Penjualan APP Selling Out",
                        "order": 0,
                        "description": "<p>Added import of APP selling-out raw data files into the Sales module.</p>",
                        "description_en": "<p>Added import of APP selling-out raw data files into the Sales module.</p>",
                        "description_ind": "<p>Menambahkan modul impor berkas data mentah transaksi penjualan APP ke dalam modul Sales.</p>",
                    },
                ],
            },
            {
                "version_number": "2.5",
                "release_date": date(2026, 8, 27),
                "title": "alpha",
                "title_en": "Healthcare Professional (HCP) & Hospital Directory",
                "title_ind": "Direktori Tenaga Medis (HCP) & Rumah Sakit",
                "description": (
                    "<p><b>Healthcare Professional (HCP)</b></p>"
                    "<p><span>Adds Healthcare Professional and Hospital directories with profiles, analytics, and filtering, fully localized in English and Indonesian.</span></p>"
                ),
                "description_en": (
                    "<p><b>Healthcare Professional (HCP)</b></p>"
                    "<p><span>Adds Healthcare Professional and Hospital directories with profiles, analytics, and filtering, fully localized in English and Indonesian.</span></p>"
                ),
                "description_ind": (
                    "<p><b>Tenaga Kesehatan Profesional (HCP) & Rumah Sakit</b></p>"
                    "<p><span>Menambahkan direktori dokter dan rumah sakit lengkap dengan profil, analitik, dan filter yang terlokalisasi penuh dalam Bahasa Indonesia dan Bahasa Inggris.</span></p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Healthcare Professional Directory",
                        "title_en": "Healthcare Professional (HCP) Directory",
                        "title_ind": "Direktori Tenaga Kesehatan (HCP)",
                        "order": 1,
                        "description": "<p>Added HCP list, profile, and analytics dashboard with map view and charts.</p>",
                        "description_en": "<p>Added HCP list, profile, and analytics dashboard with map view and charts.</p>",
                        "description_ind": "<p>Menambahkan daftar dokter/HCP, profil, serta dashboard analitik dilengkapi peta sebaran dan grafik.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Hospital Directory",
                        "title_en": "Hospital Directory & Profiles",
                        "title_ind": "Direktori Rumah Sakit & Profil",
                        "order": 2,
                        "description": "<p>Added Hospital list and profile pages, including facility, bed, and services detail.</p>",
                        "description_en": "<p>Added Hospital list and profile pages, including facility, bed, and services detail.</p>",
                        "description_ind": "<p>Menambahkan daftar rumah sakit dan halaman profil, termasuk rincian fasilitas, tempat tidur, dan layanan medis.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Cascading Filters",
                        "title_en": "Cascading Geographical Filters",
                        "title_ind": "Filter Bertingkat (Cascading Filters)",
                        "order": 3,
                        "description": "<p>Selecting a specialization or type now narrows province/regency options to only those with matching data.</p>",
                        "description_en": "<p>Selecting a specialization or type now narrows province/regency options to only those with matching data.</p>",
                        "description_ind": "<p>Memilih spesialisasi atau tipe kini otomatis membatasi opsi provinsi/kabupaten sesuai ketersediaan data.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Click-Anywhere Filter Checkboxes",
                        "title_en": "Click-Anywhere Filter Checkboxes",
                        "title_ind": "Centang Filter Klik Label",
                        "order": 4,
                        "description": "<p>Filter checkboxes are now selectable by clicking the label, not just the box.</p>",
                        "description_en": "<p>Filter checkboxes are now selectable by clicking the label, not just the box.</p>",
                        "description_ind": "<p>Kotak centang filter kini dapat dipilih dengan mengklik teks label, tidak hanya pada kotaknya.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Full Localization",
                        "title_en": "Full Bilingual Localization",
                        "title_ind": "Lokalisasi Dua Bahasa Penuh",
                        "order": 5,
                        "description": "<p>Added English/Indonesian translation across HCP and Hospital pages, persisted across navigation.</p>",
                        "description_en": "<p>Added English/Indonesian translation across HCP and Hospital pages, persisted across navigation.</p>",
                        "description_ind": "<p>Penerapan terjemahan Bahasa Inggris dan Bahasa Indonesia pada seluruh halaman HCP dan Rumah Sakit.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Query Optimization",
                        "title_en": "Database Query Optimization",
                        "title_ind": "Optimasi Kueri Basis Data",
                        "order": 6,
                        "description": "<p>Reduced duplicate COUNT/aggregate queries across dashboard views.</p>",
                        "description_en": "<p>Reduced duplicate COUNT/aggregate queries across dashboard views.</p>",
                        "description_ind": "<p>Mengurangi kueri agregasi dan COUNT duplikat untuk mempercepat performa dashboard.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Hospital Profile Table Overflow",
                        "title_en": "Hospital Profile Table Overflow Fix",
                        "title_ind": "Perbaikan Overflow Tabel Profil Rumah Sakit",
                        "order": 7,
                        "description": "<p>Fixed Hospital Profile tables requiring horizontal scrolling on smaller screens.</p>",
                        "description_en": "<p>Fixed Hospital Profile tables requiring horizontal scrolling on smaller screens.</p>",
                        "description_ind": "<p>Memperbaiki tabel profil rumah sakit agar responsif tanpa overflow pada layar beresolusi kecil.</p>",
                    },
                ],
            },

            # ═══════════════════════════════════════════════════════════════
            # New Versions (3.0 to 11.10)
            # ═══════════════════════════════════════════════════════════════
            {
                "version_number": "3.0",
                "release_date": date(2026, 9, 3),
                "title": "alpha",
                "title_en": "HCP CRM Core Architecture",
                "title_ind": "Arsitektur Utama HCP CRM",
                "description": "<p><b>HCP CRM Core Architecture</b></p><p>Master data for doctors, practice locations, medical education institutions, and medical specializations.</p>",
                "description_en": "<p><b>HCP CRM Core Architecture</b></p><p>Master data for doctors, practice locations, medical education institutions, and medical specializations.</p>",
                "description_ind": "<p><b>Arsitektur Utama HCP CRM</b></p><p>Master data dokter, tempat praktik, institusi pendidikan kedokteran, dan spesialisasi medis.</p>",
                "is_current": False,
                "is_major_release": True,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Doctor & HCP Management Module",
                        "title_en": "Doctor & Healthcare Professional (HCP) Management",
                        "title_ind": "Modul Pengelolaan Dokter & Tenaga Medis (HCP)",
                        "order": 1,
                        "description": "<p>Comprehensive management of doctor profiles, SIP medical practice license numbers, educational background, specializations, and affiliated clinical practice locations.</p>",
                        "description_en": "<p>Comprehensive management of doctor profiles, SIP medical practice license numbers, educational background, specializations, and affiliated clinical practice locations.</p>",
                        "description_ind": "<p>Pencatatan profil dokter, nomor lisensi SIP, riwayat pendidikan, spesialisasi, dan tempat praktik secara komprehensif.</p>",
                    },
                ],
            },
            {
                "version_number": "5.0",
                "release_date": date(2026, 9, 8),
                "title": "alpha",
                "title_en": "Human Capital Architecture & Structure",
                "title_ind": "Arsitektur & Struktur Human Capital",
                "description": "<p><b>Human Capital Management</b></p><p>Organization units, position structures, employee assignments, and staffing hierarchy.</p>",
                "description_en": "<p><b>Human Capital Management</b></p><p>Organization units, position structures, employee assignments, and staffing hierarchy.</p>",
                "description_ind": "<p><b>Manajemen Sumber Daya Manusia (Human Capital)</b></p><p>Arsitektur organisasi, jabatan, penugasan karyawan, dan hierarki kepegawaian.</p>",
                "is_current": False,
                "is_major_release": True,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Human Capital Structure",
                        "title_en": "Human Capital Organizational Structure",
                        "title_ind": "Struktur Organisasi Human Capital",
                        "order": 1,
                        "description": "<p>Master data management for Organization units, Positions/Job Titles, Employee Assignments, and Organizational Levels.</p>",
                        "description_en": "<p>Master data management for Organization units, Positions/Job Titles, Employee Assignments, and Organizational Levels.</p>",
                        "description_ind": "<p>Pengelolaan master Organisasi, Posisi/Jabatan, Penugasan (Assignment), dan Level Karyawan.</p>",
                    },
                ],
            },
            {
                "version_number": "5.1",
                "release_date": date(2026, 9, 9),
                "title": "alpha",
                "title_en": "Professional Titles Master Data",
                "title_ind": "Data Master Gelar & Titel Profesional",
                "description": "<p>Expanded master data for employee academic degrees and professional titles.</p>",
                "description_en": "<p>Expanded master data for employee academic degrees and professional titles.</p>",
                "description_ind": "<p>Ekspansi master data gelar dan titel profesional karyawan.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Employee Title Master",
                        "title_en": "Employee Degree & Title Master Data",
                        "title_ind": "Master Gelar & Titel Karyawan",
                        "order": 1,
                        "description": "<p>Management of academic degrees and professional designations for employees.</p>",
                        "description_en": "<p>Management of academic degrees and professional designations for employees.</p>",
                        "description_ind": "<p>Pengelolaan gelar akademik dan titel profesional karyawan.</p>",
                    },
                ],
            },
            {
                "version_number": "5.2",
                "release_date": date(2026, 9, 9),
                "title": "alpha",
                "title_en": "Position Level Hierarchy Validation",
                "title_ind": "Validasi Tingkat Level Jabatan",
                "description": "<p>Position level validation and organizational authority boundary enforcement.</p>",
                "description_en": "<p>Position level validation and organizational authority boundary enforcement.</p>",
                "description_ind": "<p>Validasi level posisi dan pembatasan wewenang jabatan dalam organisasi.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Position Level Validation",
                        "title_en": "Position Level Hierarchy Validation",
                        "title_ind": "Validasi Tingkat Level Jabatan",
                        "order": 1,
                        "description": "<p>Implementation of tiered grading and hierarchical validation on company position structures.</p>",
                        "description_en": "<p>Implementation of tiered grading and hierarchical validation on company position structures.</p>",
                        "description_ind": "<p>Penerapan level bertingkat dan validasi hierarki pada struktur posisi/jabatan perusahaan.</p>",
                    },
                ],
            },
            {
                "version_number": "5.3",
                "release_date": date(2026, 9, 10),
                "title": "alpha",
                "title_en": "Employee Assignment Changelist & Filtering",
                "title_ind": "Tampilan Penugasan Karyawan & Filter Jabatan",
                "description": "<p>Enhanced employee assignment filters and active tenure visibility on admin changelists.</p>",
                "description_en": "<p>Enhanced employee assignment filters and active tenure visibility on admin changelists.</p>",
                "description_ind": "<p>Peningkatan filter penugasan karyawan dan visibilitas masa jabatan aktif pada admin changelist.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Employee Assignment View",
                        "title_en": "Employee Assignment View & Active Status Filter",
                        "title_ind": "Tampilan Penugasan Karyawan & Filter Status Aktif",
                        "order": 1,
                        "description": "<p>Refined employee assignment changelist display and active position status filtering.</p>",
                        "description_en": "<p>Refined employee assignment changelist display and active position status filtering.</p>",
                        "description_ind": "<p>Penyempurnaan tampilan penugasan karyawan dan filter status jabatan aktif.</p>",
                    },
                ],
            },
            {
                "version_number": "5.4",
                "release_date": date(2026, 9, 10),
                "title": "alpha",
                "title_en": "Organization Tree Structure Optimization",
                "title_ind": "Optimasi Pohon Struktur Organisasi",
                "description": "<p>Optimized organization tree and multi-level position hierarchy.</p>",
                "description_en": "<p>Optimized organization tree and multi-level position hierarchy.</p>",
                "description_ind": "<p>Penyempurnaan pohon organisasi dan hierarki jabatan bertingkat.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Organization Hierarchy Tree",
                        "title_en": "Organization Hierarchy Tree Optimization",
                        "title_ind": "Optimasi Relasi Pohon Hierarki Organisasi",
                        "order": 1,
                        "description": "<p>Optimized parent-child relational mappings for corporate organization units.</p>",
                        "description_en": "<p>Optimized parent-child relational mappings for corporate organization units.</p>",
                        "description_ind": "<p>Optimasi relasi parent-child pada master struktur organisasi perusahaan.</p>",
                    },
                ],
            },
            {
                "version_number": "5.5",
                "release_date": date(2026, 9, 10),
                "title": "alpha",
                "title_en": "ProInt Enterprise HR Synchronization",
                "title_ind": "Otomasi Sinkronisasi HR ProInt",
                "description": "<p>Automated personnel and employee data synchronization from the external ProInt system.</p>",
                "description_en": "<p>Automated personnel and employee data synchronization from the external ProInt system.</p>",
                "description_ind": "<p>Otomasi sinkronisasi data personil dan karyawan dari sistem ProInt eksternal.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "ProInt Sync Command",
                        "title_en": "ProInt Automated Data Sync Command",
                        "title_ind": "Perintah Otomatis Sinkronisasi ProInt",
                        "order": 1,
                        "description": "<p>Automated management command for synchronizing master employee and position records from the ProInt enterprise system.</p>",
                        "description_en": "<p>Automated management command for synchronizing master employee and position records from the ProInt enterprise system.</p>",
                        "description_ind": "<p>Perintah otomatis untuk sinkronisasi data master karyawan dan jabatan dari sistem ProInt.</p>",
                    },
                ],
            },
            {
                "version_number": "6.0",
                "release_date": date(2026, 9, 16),
                "title": "alpha",
                "title_en": "Item Price Management & Geographic Master",
                "title_ind": "Manajemen Harga Produk & Master Geografis",
                "description": "<p><b>Item Price & Geographic Master</b></p><p>Centralized product pricing module and hierarchical geographic location structure.</p>",
                "description_en": "<p><b>Item Price & Geographic Master</b></p><p>Centralized product pricing module and hierarchical geographic location structure.</p>",
                "description_ind": "<p><b>Manajemen Harga Produk & Master Geografis</b></p><p>Rilis modul harga barang terpusat dan struktur master data wilayah geografis.</p>",
                "is_current": False,
                "is_major_release": True,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Item Price Management",
                        "title_en": "Item Price Management & Export",
                        "title_ind": "Manajemen Harga Produk & Ekspor CSV",
                        "order": 1,
                        "description": "<p>Item price management with manual price entry, server-side pagination, and CSV export capabilities.</p>",
                        "description_en": "<p>Item price management with manual price entry, server-side pagination, and CSV export capabilities.</p>",
                        "description_ind": "<p>Manajemen harga item dengan fitur penambahan manual, server-side pagination, dan ekspor CSV.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Geographic Location Hierarchy",
                        "title_en": "Multi-Level Geographic Location Hierarchy",
                        "title_ind": "Hierarki Wilayah Geografis Bertingkat",
                        "order": 2,
                        "description": "<p>Multi-tiered geographical master data (Country, Province, Regency/City, District, Village).</p>",
                        "description_en": "<p>Multi-tiered geographical master data (Country, Province, Regency/City, District, Village).</p>",
                        "description_ind": "<p>Master data hierarki wilayah bertingkat (Negara, Provinsi, Kota/Kabupaten, Kecamatan, Kelurahan).</p>",
                    },
                ],
            },
            {
                "version_number": "6.1",
                "release_date": date(2026, 9, 16),
                "title": "alpha",
                "title_en": "Text-Only Organogram & Sales Analytics",
                "title_ind": "Organogram Teks & Analitik Penjualan",
                "description": "<p>Lightweight organizational tree visualizer and sales analytics dashboards.</p>",
                "description_en": "<p>Lightweight organizational tree visualizer and sales analytics dashboards.</p>",
                "description_ind": "<p>Visualisasi struktur bagan organisasi ringkas dan dashboard analitik penjualan.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Text-Only Organogram Tree",
                        "title_en": "Text-Based Organogram Tree View",
                        "title_ind": "Bagan Pohon Organogram Teks",
                        "order": 1,
                        "description": "<p>Informative and lightweight textual tree view of the company organizational hierarchy.</p>",
                        "description_en": "<p>Informative and lightweight textual tree view of the company organizational hierarchy.</p>",
                        "description_ind": "<p>Tampilan bagan pohon hierarki struktur organisasi perusahaan yang informatif dan ringkas.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Sales Analytics Dashboards",
                        "title_en": "Sales Analytics & Performance Dashboard",
                        "title_ind": "Dashboard Analitik & Performa Penjualan",
                        "order": 2,
                        "description": "<p>Interactive analytics dashboard tracking sales estimation metrics, target achievement, and trends.</p>",
                        "description_en": "<p>Interactive analytics dashboard tracking sales estimation metrics, target achievement, and trends.</p>",
                        "description_ind": "<p>Dashboard analitik interaktif untuk metrik performa estimasi penjualan dan pencapaian target.</p>",
                    },
                ],
            },
            {
                "version_number": "7.1",
                "release_date": date(2026, 9, 18),
                "title": "alpha",
                "title_en": "Sales Navigation & Territory Matrix Filter",
                "title_ind": "Navigasi Penjualan & Filter Matriks Wilayah",
                "description": "<p>Sales navigation enhancements and dynamic territory assignment filtering.</p>",
                "description_en": "<p>Sales navigation enhancements and dynamic territory assignment filtering.</p>",
                "description_ind": "<p>Penyempurnaan navigasi sidebar penjualan dan filter matriks wilayah.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Territory Assignment Matrix Filter",
                        "title_en": "Dynamic Territory Assignment Matrix Filter",
                        "title_ind": "Filter Dinamis Matriks Penugasan Wilayah",
                        "order": 1,
                        "description": "<p>Dynamic filtering of territory assignments with secure POST request handling.</p>",
                        "description_en": "<p>Dynamic filtering of territory assignments with secure POST request handling.</p>",
                        "description_ind": "<p>Penyaringan dinamis penugasan wilayah dengan pengalihan request POST yang aman.</p>",
                    },
                ],
            },
            {
                "version_number": "8.2",
                "release_date": date(2026, 9, 21),
                "title": "alpha",
                "title_en": "Territory & Distributor Outlet Alignment",
                "title_ind": "Penyelarasan Wilayah & Penugasan Outlet Distributor",
                "description": "<p><b>Territory & Distributor Alignment</b></p><p>Sales territory allocation and authorized distributor outlet assignment.</p>",
                "description_en": "<p><b>Territory & Distributor Alignment</b></p><p>Sales territory allocation and authorized distributor outlet assignment.</p>",
                "description_ind": "<p><b>Penyelarasan Wilayah & Distributor</b></p><p>Modul pembagian wilayah sales dan penugasan distributor outlet.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Territory Management Module",
                        "title_en": "Sales Territory Representative Matrix",
                        "title_ind": "Matriks Sales Representatif Wilayah",
                        "order": 1,
                        "description": "<p>Sales territory mapping and sales representative matrix structuring across operational regions.</p>",
                        "description_en": "<p>Sales territory mapping and sales representative matrix structuring across operational regions.</p>",
                        "description_ind": "<p>Pemetaan wilayah penjualan dan struktur matriks sales representatif di setiap area operasional.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Distributor Outlet Assignment",
                        "title_en": "Distributor Customer Outlet Assignment",
                        "title_ind": "Penugasan Outlet Pelanggan ke Distributor",
                        "order": 2,
                        "description": "<p>Assignment of customer outlets to authorized distributors within designated sales areas.</p>",
                        "description_en": "<p>Assignment of customer outlets to authorized distributors within designated sales areas.</p>",
                        "description_ind": "<p>Penugasan outlet pelanggan ke distributor yang berwenang di masing-masing daerah.</p>",
                    },
                ],
            },
            {
                "version_number": "8.3",
                "release_date": date(2026, 9, 25),
                "title": "alpha",
                "title_en": "Delivery Order & Stock Upload Error Resilience",
                "title_ind": "Ketahanan Error Unggah Delivery Order & Stok",
                "description": "<p>Enhanced error handling and schema validation for supply chain file uploads.</p>",
                "description_en": "<p>Enhanced error handling and schema validation for supply chain file uploads.</p>",
                "description_ind": "<p>Perbaikan penanganan error dan validasi impor berkas transaksi supply chain.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "bugfix",
                        "title": "DO Detail & Stock Upload Error Handling",
                        "title_en": "Delivery Order & Stock Upload Error Resilience",
                        "title_ind": "Penanganan Error Impor DO Detail & Stok Manufaktur",
                        "order": 1,
                        "description": "<p>Robust validation and error prevention for Delivery Order details and manufacturing stock file imports.</p>",
                        "description_en": "<p>Robust validation and error prevention for Delivery Order details and manufacturing stock file imports.</p>",
                        "description_ind": "<p>Pencegahan kegagalan impor data Delivery Order dan stok manufaktur akibat format kolom data.</p>",
                    },
                ],
            },
            {
                "version_number": "9.0",
                "release_date": date(2026, 9, 25),
                "title": "alpha",
                "title_en": "Master Currency & High-Performance Pandas Ingestion",
                "title_ind": "Master Mata Uang & Mesin Ingesti Pandas Cepat",
                "description": "<p><b>Master Currency & Pandas Import</b></p><p>Global currency management and high-performance bulk data imports powered by Pandas.</p>",
                "description_en": "<p><b>Master Currency & Pandas Import</b></p><p>Global currency management and high-performance bulk data imports powered by Pandas.</p>",
                "description_ind": "<p><b>Master Mata Uang & Impor Pandas</b></p><p>Modul master mata uang global serta peningkatan performa impor data massal berbasis Pandas.</p>",
                "is_current": False,
                "is_major_release": True,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Master Currency Management",
                        "title_en": "International Currency Management",
                        "title_ind": "Manajemen Data Master Mata Uang Internasional",
                        "order": 1,
                        "description": "<p>Global currency management including international currency symbols, exchange formats, and ISO codes.</p>",
                        "description_en": "<p>Global currency management including international currency symbols, exchange formats, and ISO codes.</p>",
                        "description_ind": "<p>Pengelolaan data mata uang internasional, simbol, dan kode ISO standar per negara.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Pandas Batch Import Engine",
                        "title_en": "High-Performance Pandas Batch Import Engine",
                        "title_ind": "Mesin Impor Massal Berbasis Pandas",
                        "order": 2,
                        "description": "<p>High-performance batch processing engine for large Excel and CSV data imports across administrative views.</p>",
                        "description_en": "<p>High-performance batch processing engine for large Excel and CSV data imports across administrative views.</p>",
                        "description_ind": "<p>Peningkatan performa impor file Excel/CSV berukuran besar pada seluruh antarmuka admin menggunakan Pandas.</p>",
                    },
                ],
            },
            {
                "version_number": "10.0",
                "release_date": date(2026, 9, 25),
                "title": "alpha",
                "title_en": "Manufacturing Daily Stock Aggregation",
                "title_ind": "Agregasi Stok Harian Pabrik Manufaktur",
                "description": "<p><b>Manufacturing Stock Aggregation</b></p><p>Daily factory inventory aggregation and date normalization enhancements.</p>",
                "description_en": "<p><b>Manufacturing Stock Aggregation</b></p><p>Daily factory inventory aggregation and date normalization enhancements.</p>",
                "description_ind": "<p><b>Agregasi Stok Manufaktur</b></p><p>Agregasi data stok harian manufaktur dan penyesuaian penanganan tanggal.</p>",
                "is_current": False,
                "is_major_release": True,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Manufacturing Stock Aggregation",
                        "title_en": "Factory Stock TruncDate Query Aggregation",
                        "title_ind": "Agregasi Stok Harian Pabrik TruncDate",
                        "order": 1,
                        "description": "<p>TruncDate query optimization for high-accuracy aggregation and historical tracking of factory daily stocks.</p>",
                        "description_en": "<p>TruncDate query optimization for high-accuracy aggregation and historical tracking of factory daily stocks.</p>",
                        "description_ind": "<p>Optimasi query TruncDate untuk agregasi stok harian pabrik secara akurat.</p>",
                    },
                ],
            },
            {
                "version_number": "10.1",
                "release_date": date(2026, 9, 28),
                "title": "alpha",
                "title_en": "HCP Directory Indexing & UI Speedup",
                "title_ind": "Pengindeksan Direktori Dokter & Akselerasi UI",
                "description": "<p>Performance optimization, index tuning, and UI speedups for medical professional directories.</p>",
                "description_en": "<p>Performance optimization, index tuning, and UI speedups for medical professional directories.</p>",
                "description_ind": "<p>Peningkatan antarmuka daftar dokter, paginasi, dan kecepatan sorting data HCP.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "HCP Directory Indexing & UI Speedup",
                        "title_en": "HCP Directory Indexing & UI Speedup",
                        "title_ind": "Pengindeksan Direktori Dokter & Akselerasi UI",
                        "order": 1,
                        "description": "<p>Accelerated load performance for hundreds of thousands of medical professional records and improved specialization filters.</p>",
                        "description_en": "<p>Accelerated load performance for hundreds of thousands of medical professional records and improved specialization filters.</p>",
                        "description_ind": "<p>Akselerasi loading data ratusan ribu dokter dan perbaikan filter spesialisasi.</p>",
                    },
                ],
            },
            {
                "version_number": "10.2",
                "release_date": date(2026, 9, 28),
                "title": "alpha",
                "title_en": "Hospital Sales Performance & Date Filter Popover",
                "title_ind": "Performa Penjualan RS & Filter Periode Popover",
                "description": "<p>Interactive pharmaceutical sales dashboards for hospitals and compact currency views.</p>",
                "description_en": "<p>Interactive pharmaceutical sales dashboards for hospitals and compact currency views.</p>",
                "description_ind": "<p>Penyempurnaan dashboard analitik performa penjualan rumah sakit dan outlet medis.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Hospital Sales Performance Dashboard",
                        "title_en": "Hospital Sales Performance Interactive Dashboard",
                        "title_ind": "Dashboard Interaktif Performa Penjualan Rumah Sakit",
                        "order": 1,
                        "description": "<p>Interactive trend charts for pharmaceutical sales performance segmented by hospital and customer outlet.</p>",
                        "description_en": "<p>Interactive trend charts for pharmaceutical sales performance segmented by hospital and customer outlet.</p>",
                        "description_ind": "<p>Grafik tren interaktif penjualan produk farmasi berdasarkan rumah sakit dan outlet pelanggan.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Period Filter Popover & Compact IDR Currency",
                        "title_en": "Period Filter Popover & Compact IDR Formatting",
                        "title_ind": "Filter Periode Tanggal Popover & Format Ringkas Rupiah",
                        "order": 2,
                        "description": "<p>Interactive date period filter popover and compact IDR currency formatting on charts and summary cards.</p>",
                        "description_en": "<p>Interactive date period filter popover and compact IDR currency formatting on charts and summary cards.</p>",
                        "description_ind": "<p>Filter periode tanggal popover interaktif serta format ringkas nominal rupiah pada grafik dan kartu ringkasan.</p>",
                    },
                ],
            },
            {
                "version_number": "10.3",
                "release_date": date(2026, 9, 29),
                "title": "alpha",
                "title_en": "Distributor Order Entry & UoM Conversion",
                "title_ind": "Pencatatan Pesanan Distributor & Konversi Satuan",
                "description": "<p>Distributor purchase order processing with automated calculation and unit-of-measure conversion.</p>",
                "description_en": "<p>Distributor purchase order processing with automated calculation and unit-of-measure conversion.</p>",
                "description_ind": "<p>Peningkatan modul distribusi dan purchase order untuk jaringan distributor.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Distributor Order Processing",
                        "title_en": "Distributor Order Entry & UoM Conversion",
                        "title_ind": "Pencatatan Pesanan Distributor & Konversi UoM",
                        "order": 1,
                        "description": "<p>Distributor order entry workflows featuring automatic quantity calculation and Unit of Measure (UoM) conversion.</p>",
                        "description_en": "<p>Distributor order entry workflows featuring automatic quantity calculation and Unit of Measure (UoM) conversion.</p>",
                        "description_ind": "<p>Fitur pencatatan pesanan distributor dengan kalkulasi otomatis jumlah dan satuan (UoM).</p>",
                    },
                ],
            },
            {
                "version_number": "11.0",
                "release_date": date(2026, 9, 28),
                "title": "alpha",
                "title_en": "Purchase Order Management & QAD ERP Integration",
                "title_ind": "Modul Purchase Order & Integrasi ERP QAD",
                "description": "<p><b>Supply Chain PO & QAD ERP</b></p><p>Core Purchase Order workflows and real-time synchronization with manufacturing ERP QAD.</p>",
                "description_en": "<p><b>Supply Chain PO & QAD ERP</b></p><p>Core Purchase Order workflows and real-time synchronization with manufacturing ERP QAD.</p>",
                "description_ind": "<p><b>Purchase Order Supply Chain & ERP QAD</b></p><p>Rilis modul utama Purchase Order supply chain dan sinkronisasi ERP manufaktur QAD.</p>",
                "is_current": False,
                "is_major_release": True,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Purchase Order Management Module",
                        "title_en": "Purchase Order Lifecycle Management Module",
                        "title_ind": "Modul Manajemen Siklus Purchase Order (PO)",
                        "order": 1,
                        "description": "<p>Supply chain purchase order management (PO Header & Detail), multi-level approval workflows, and branch delivery tracking.</p>",
                        "description_en": "<p>Supply chain purchase order management (PO Header & Detail), multi-level approval workflows, and branch delivery tracking.</p>",
                        "description_ind": "<p>Pengelolaan pemesanan barang (PO Header & Detail), status persetujuan berjenjang, dan tracking pengiriman cabang.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Manufacturing Item & QAD Integration",
                        "title_en": "Manufacturing Item & QAD ERP Live Sync",
                        "title_ind": "Integrasi Item Manufaktur & Live Sync QAD ERP",
                        "order": 2,
                        "description": "<p>Real-time synchronization of manufacturing item availability and inventory with enterprise QAD ERP data.</p>",
                        "description_en": "<p>Real-time synchronization of manufacturing item availability and inventory with enterprise QAD ERP data.</p>",
                        "description_ind": "<p>Sinkronisasi status ketersediaan barang manufaktur secara langsung dengan data ERP QAD.</p>",
                    },
                ],
            },
            {
                "version_number": "11.1",
                "release_date": date(2026, 9, 28),
                "title": "alpha",
                "title_en": "Strict Password Policies & Centralized Audit Logging",
                "title_ind": "Kebijakan Kata Sandi Ketat & Log Audit Terpusat",
                "description": "<p>Enforced password security policies, history checks, and centralized audit trail logging.</p>",
                "description_en": "<p>Enforced password security policies, history checks, and centralized audit trail logging.</p>",
                "description_ind": "<p>Penerapan kebijakan kata sandi ketat dan pencatatan jejak audit (audit log) sistem.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "security",
                        "title": "Strict Password Policy Enforcement",
                        "title_en": "Strict Password Policy Enforcement",
                        "title_ind": "Penerapan Kebijakan Kata Sandi Ketat",
                        "order": 1,
                        "description": "<p>Enforcement of password complexity rules, historical password reuse prevention, and expiration notifications.</p>",
                        "description_en": "<p>Enforcement of password complexity rules, historical password reuse prevention, and expiration notifications.</p>",
                        "description_ind": "<p>Validasi kekuatan kata sandi, pemeriksaan riwayat penggunaan password, serta notifikasi kadaluarsa.</p>",
                    },
                    {
                        "feature_type": "security",
                        "title": "Centralized System Activity Logging",
                        "title_en": "Centralized System Audit & Activity Logging",
                        "title_ind": "Pencatatan Log Aktivitas & Audit Sistem Terpusat",
                        "order": 2,
                        "description": "<p>Comprehensive audit logging of user authentication events, access changes, and data modifications.</p>",
                        "description_en": "<p>Comprehensive audit logging of user authentication events, access changes, and data modifications.</p>",
                        "description_ind": "<p>Pencatatan riwayat aktivitas login dan manipulasi data sistem untuk kebutuhan audit keamanan.</p>",
                    },
                ],
            },
            {
                "version_number": "11.2",
                "release_date": date(2026, 9, 29),
                "title": "alpha",
                "title_en": "Distributor Item Grouping & Schema Sync",
                "title_ind": "Pengelompokan Item Distributor & Sinkronisasi Skema",
                "description": "<p>Distribution data schema consolidation and enhanced product item grouping.</p>",
                "description_en": "<p>Distribution data schema consolidation and enhanced product item grouping.</p>",
                "description_ind": "<p>Sinkronisasi skema data distribusi dan penyempurnaan pengelompokan item distributor.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Distributor Item Grouping",
                        "title_en": "Distributor Item Grouping & Hierarchy Mapping",
                        "title_ind": "Pengelompokan Item Distributor & Pemetaan Hierarki",
                        "order": 1,
                        "description": "<p>Enhanced distributor item categorization and unified integration with master product hierarchies.</p>",
                        "description_en": "<p>Enhanced distributor item categorization and unified integration with master product hierarchies.</p>",
                        "description_ind": "<p>Peningkatan manajemen pengelompokan barang distributor dan integrasi hierarki produk.</p>",
                    },
                ],
            },
            {
                "version_number": "11.4",
                "release_date": date(2026, 9, 30),
                "title": "alpha",
                "title_en": "Dynamic Bilingual UI & Standardized Admin Filters",
                "title_ind": "Dukungan UI Dua Bahasa & Standardisasi Filter Admin",
                "description": "<p>Full dynamic bilingual translation system (ID & EN) and standardized admin changelist filters.</p>",
                "description_en": "<p>Full dynamic bilingual translation system (ID & EN) and standardized admin changelist filters.</p>",
                "description_ind": "<p>Integrasi sistem translasi dinamis dua bahasa (Bahasa Indonesia dan English) dan standardisasi filter admin.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Dynamic Bilingual UI Support",
                        "title_en": "Dynamic Bilingual UI Localization (ID & EN)",
                        "title_ind": "Dukungan UI Dua Bahasa Dinamis (ID & EN)",
                        "order": 1,
                        "description": "<p>Full bilingual translation support (Indonesian & English) across dashboard views, forms, navigation, and data tables.</p>",
                        "description_en": "<p>Full bilingual translation support (Indonesian & English) across dashboard views, forms, navigation, and data tables.</p>",
                        "description_ind": "<p>Dukungan penuh translasi bahasa (ID & EN) pada menu dashboard, form, navigasi, dan tabel aplikasi.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Standardized Admin Views & Filters",
                        "title_en": "Standardized Admin Filters & Pagination",
                        "title_ind": "Standardisasi Filter & Paginasi Admin",
                        "order": 2,
                        "description": "<p>Consistent active status filtering, date range pickers, and uniform server-side pagination across the admin interface.</p>",
                        "description_en": "<p>Consistent active status filtering, date range pickers, and uniform server-side pagination across the admin interface.</p>",
                        "description_ind": "<p>Penyelarasan filter status aktif, tanggal, dan pagination pada antarmuka admin.</p>",
                    },
                ],
            },
            {
                "version_number": "11.5",
                "release_date": date(2026, 10, 1),
                "title": "alpha",
                "title_en": "Annual Cycle Target Module & CI/CD Pipeline",
                "title_ind": "Modul Target Penjualan (Cycle Target) & Pipeline CI/CD",
                "description": "<p>Annual sales planning (Cycle Target) and automated build and deployment pipelines.</p>",
                "description_en": "<p>Annual sales planning (Cycle Target) and automated build and deployment pipelines.</p>",
                "description_ind": "<p>Penambahan modul perencanaan target penjualan tahunan (Cycle Target) dan otomatisasi pipeline deployment.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Annual Sales Target Module (Cycle Target)",
                        "title_en": "Annual Sales Target Module (Cycle Target)",
                        "title_ind": "Modul Target Penjualan Tahunan (Cycle Target)",
                        "order": 1,
                        "description": "<p>Annual sales planning module allowing target input, automated calculations, and performance tracking across sales tiers (MR, AM, RM).</p>",
                        "description_en": "<p>Annual sales planning module allowing target input, automated calculations, and performance tracking across sales tiers (MR, AM, RM).</p>",
                        "description_ind": "<p>Fitur input, kalkulasi, dan pemantauan target penjualan berbasis hierarki sales (MR, AM, RM).</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Automated Build & Deployment Pipeline",
                        "title_en": "Automated Build & Deployment Jenkins Pipeline",
                        "title_ind": "Pipeline Build & Deployment Otomatis Jenkins",
                        "order": 2,
                        "description": "<p>Enhanced CI/CD Jenkinsfile deployment scripts for automated, stable staging and production rollouts.</p>",
                        "description_en": "<p>Enhanced CI/CD Jenkinsfile deployment scripts for automated, stable staging and production rollouts.</p>",
                        "description_ind": "<p>Peningkatan kestabilan skrip deployment Jenkinsfile untuk rilis staging dan produksi secara otomatis.</p>",
                    },
                ],
            },
            {
                "version_number": "11.6",
                "release_date": date(2026, 10, 1),
                "title": "alpha",
                "title_en": "Database Indexing & Schema Consolidation",
                "title_ind": "Pengindeksan Database & Konsolidasi Skema",
                "description": "<p>Database schema optimizations, relational constraint hardening, and query index performance tuning.</p>",
                "description_en": "<p>Database schema optimizations, relational constraint hardening, and query index performance tuning.</p>",
                "description_ind": "<p>Pembaruan skema database, migrasi relasi data master, dan optimasi query indeks.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Database Indexing & Schema Consolidation",
                        "title_en": "Database Composite Indexing & Relational Tuning",
                        "title_ind": "Pengindeksan Komposit Database & Penyelarasan Relasi",
                        "order": 1,
                        "description": "<p>Strengthened foreign key relations, schema consolidation, and composite search index optimization on core tables.</p>",
                        "description_en": "<p>Strengthened foreign key relations, schema consolidation, and composite search index optimization on core tables.</p>",
                        "description_ind": "<p>Penguatan struktur relasi tabel dan penambahan indeks pencarian pada entitas inti.</p>",
                    },
                ],
            },
            {
                "version_number": "11.7",
                "release_date": date(2026, 10, 2),
                "title": "alpha",
                "title_en": "Centralized Synology Server Storage Mounting",
                "title_ind": "Penyimpanan Terpusat Server Synology",
                "description": "<p>Centralized network file storage mounting on Synology servers for application documents and media.</p>",
                "description_en": "<p>Centralized network file storage mounting on Synology servers for application documents and media.</p>",
                "description_ind": "<p>Penyempurnaan infrastruktur penyimpanan berkas dan aset sistem terintegrasi ke Synology server.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Synology Server Storage Mounting",
                        "title_en": "Centralized Synology Storage Mounting",
                        "title_ind": "Mounting Penyimpanan Terpusat Server Synology",
                        "order": 1,
                        "description": "<p>Centralized network media storage configuration on Synology servers for secure application asset and document storage.</p>",
                        "description_en": "<p>Centralized network media storage configuration on Synology servers for secure application asset and document storage.</p>",
                        "description_ind": "<p>Konfigurasi media storage terpusat pada Synology server untuk seluruh aset dan dokumen aplikasi.</p>",
                    },
                ],
            },
            {
                "version_number": "11.10",
                "release_date": date(2026, 10, 2),
                "title": "alpha",
                "title_en": "User Preferences, Encrypted Storage, Anti-Debug & Search Optimization",
                "title_ind": "Preferensi Pengguna, Enkripsi Berkas, Anti-Debug & Optimasi Pencarian Admin",
                "description": (
                    "<p><b>User Profile & Security Notifications</b></p>"
                    "<p>User profile preference controls, encrypted Synology file uploads, security notification emails, anti-debugging DevTools protection, and global ForeignKey lookup optimization across all 182 admin modules.</p>"
                ),
                "description_en": (
                    "<p><b>User Profile & Security Notifications</b></p>"
                    "<p>User profile preference controls, encrypted Synology file uploads, security notification emails, anti-debugging DevTools protection, and global ForeignKey lookup optimization across all 182 admin modules.</p>"
                ),
                "description_ind": (
                    "<p><b>Profil Pengguna & Notifikasi Keamanan</b></p>"
                    "<p>Pembaruan pada preferensi profil pengguna, enkripsi file upload ke Synology, email notifikasi keamanan, proteksi anti-debugging DevTools, serta perbaikan performa pencarian di seluruh panel admin.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "User Profile Language & Notification Preferences",
                        "title_en": "User Profile Language & Notification Preferences",
                        "title_ind": "Preferensi Bahasa Profil Pengguna & Notifikasi",
                        "order": 1,
                        "description": (
                            "<p>Users can select their default interface language (Indonesian / English) "
                            "and toggle security email notification switches directly on their profile page.</p>"
                        ),
                        "description_en": (
                            "<p>Users can select their default interface language (Indonesian / English) "
                            "and toggle security email notification switches directly on their profile page.</p>"
                        ),
                        "description_ind": (
                            "<p>Pengguna dapat memilih bahasa antarmuka default (Bahasa Indonesia / English) "
                            "dan mengatur switch notifikasi email keamanan langsung pada halaman profil.</p>"
                        ),
                    },
                    {
                        "feature_type": "security",
                        "title": "Encrypted File & Asset Uploads",
                        "title_en": "Encrypted File & Asset Uploads",
                        "title_ind": "Enkripsi Unggahan Berkas & Aset",
                        "order": 2,
                        "description": (
                            "<p>Uploaded filenames and storage paths (documents, profile pictures) are automatically encrypted securely "
                            "before being saved to Synology storage.</p>"
                        ),
                        "description_en": (
                            "<p>Uploaded filenames and storage paths (documents, profile pictures) are automatically encrypted securely "
                            "before being saved to Synology storage.</p>"
                        ),
                        "description_ind": (
                            "<p>Nama dan path file yang diunggah (dokumen, foto profil) otomatis dienkripsi secara aman "
                            "sebelum disimpan ke server Synology.</p>"
                        ),
                    },
                    {
                        "feature_type": "security",
                        "title": "Anti-Debugging DevTools Protection",
                        "title_en": "Anti-Debugging DevTools Trap Protection",
                        "title_ind": "Proteksi Anti-Debugging DevTools",
                        "order": 3,
                        "description": (
                            "<p>Browser inspection protection automatically triggers a debugger trap when Developer Tools are opened "
                            "without disabling standard right-click functionality.</p>"
                        ),
                        "description_en": (
                            "<p>Browser inspection protection automatically triggers a debugger trap when Developer Tools are opened "
                            "without disabling standard right-click functionality.</p>"
                        ),
                        "description_ind": (
                            "<p>Proteksi inspeksi browser otomatis memicu debugger trap saat Developer Tools dibuka "
                            "tanpa mengunci fungsi klik kanan pada halaman.</p>"
                        ),
                    },
                    {
                        "feature_type": "improvement",
                        "title": "GitLab-Style Security Notification Emails",
                        "title_en": "GitLab-Style Security Notification Emails",
                        "title_ind": "Email Notifikasi Keamanan Bergaya GitLab",
                        "order": 4,
                        "description": (
                            "<p>Security notification emails for login events and password changes redesigned with modern layout "
                            "and full bilingual support based on user account preferences.</p>"
                        ),
                        "description_en": (
                            "<p>Security notification emails for login events and password changes redesigned with modern layout "
                            "and full bilingual support based on user account preferences.</p>"
                        ),
                        "description_ind": (
                            "<p>Desain email notifikasi login dan perubahan password diperbarui dengan tata letak modern "
                            "dan dukungan multibahasa sesuai preferensi akun pengguna.</p>"
                        ),
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Admin Global Search Optimization",
                        "title_en": "Admin Global Search & ForeignKey Optimization",
                        "title_ind": "Optimalisasi Pencarian Global & Relasi Admin",
                        "order": 5,
                        "description": (
                            "<p>Optimization and bugfixes across search filters in all 182 admin modules supporting "
                            "seamless ForeignKey relational lookups.</p>"
                        ),
                        "description_en": (
                            "<p>Optimization and bugfixes across search filters in all 182 admin modules supporting "
                            "seamless ForeignKey relational lookups.</p>"
                        ),
                        "description_ind": (
                            "<p>Optimalisasi dan perbaikan seluruh filter pencarian pada 182 modul admin untuk mendukung "
                            "lookup relasi ForeignKey tanpa kendala.</p>"
                        ),
                    },
                ],
            },
            {
                "version_number": "11.11",
                "release_date": date(2026, 10, 5),
                "title": "alpha",
                "title_en": "Territory Matrix Optimization, Selling Out Coverage & Security Polish",
                "title_ind": "Optimasi Matriks Teritori, Riwayat Coverage Penjualan & Penyempurnaan Keamanan",
                "description": (
                    "<p><b>Territory Management & Selling Out Coverage Enhancement</b></p>"
                    "<p>High-performance Territory Assignment Matrix with AJAX cascading filters, Selling Out Coverage History by invoice date, expanded relational admin search, and security notification email template polish.</p>"
                ),
                "description_en": (
                    "<p><b>Territory Management & Selling Out Coverage Enhancement</b></p>"
                    "<p>High-performance Territory Assignment Matrix with AJAX cascading filters, Selling Out Coverage History by invoice date, expanded relational admin search, and security notification email template polish.</p>"
                ),
                "description_ind": (
                    "<p><b>Peningkatan Manajemen Teritori & Coverage Penjualan</b></p>"
                    "<p>Peningkatan performa Matriks Penugasan Teritori dengan filter AJAX berjenjang, Riwayat Coverage Selling Out berdasarkan tanggal faktur, ekspansi pencarian relasional admin sales, dan penyempurnaan template email notifikasi keamanan.</p>"
                ),
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Territory Assignment Matrix & AJAX Partial Loading",
                        "title_en": "Territory Assignment Matrix & AJAX Partial Loading",
                        "title_ind": "Matriks Penugasan Teritori & Pemuatan Parsial AJAX",
                        "order": 1,
                        "description": (
                            "<p>Faster territory assignment matrix with AJAX cascading business filters, "
                            "cached partial row rendering, and regency tabs for seamless navigation.</p>"
                        ),
                        "description_en": (
                            "<p>Faster territory assignment matrix with AJAX cascading business filters, "
                            "cached partial row rendering, and regency tabs for seamless navigation.</p>"
                        ),
                        "description_ind": (
                            "<p>Peningkatan performa matriks penugasan teritori dengan filter bisnis berjenjang berbasis AJAX, "
                            "pemuatan baris tabel secara parsial (cached), dan navigasi tab kabupaten/kota.</p>"
                        ),
                    },
                    {
                        "feature_type": "new",
                        "title": "Selling Out Coverage History by Invoice Date",
                        "title_en": "Selling Out Coverage History by Invoice Date",
                        "title_ind": "Riwayat Cakupan Penjualan Berdasarkan Tanggal Faktur",
                        "order": 2,
                        "description": (
                            "<p>Coverage overview selling out history now accurately tracks transaction allocations "
                            "based on customer and product group assignments on the specific invoice date.</p>"
                        ),
                        "description_en": (
                            "<p>Coverage overview selling out history now accurately tracks transaction allocations "
                            "based on customer and product group assignments on the specific invoice date.</p>"
                        ),
                        "description_ind": (
                            "<p>Pelacakan riwayat selling out pada ringkasan coverage kini menghitung transaksi "
                            "berdasarkan penugasan pelanggan dan grup produk yang valid pada tanggal faktur.</p>"
                        ),
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Sales Admin & Relational Search Enhancement",
                        "title_en": "Sales Admin & Relational Search Enhancement",
                        "title_ind": "Penyempurnaan Pencarian Relasional Modul Sales Admin",
                        "order": 3,
                        "description": (
                            "<p>Expanded search capability on Sales and Selling Out admin modules with deep relational lookups "
                            "for groups, subgroups, items, MR, AM, and RM.</p>"
                        ),
                        "description_en": (
                            "<p>Expanded search capability on Sales and Selling Out admin modules with deep relational lookups "
                            "for groups, subgroups, items, MR, AM, and RM.</p>"
                        ),
                        "description_ind": (
                            "<p>Peningkatan kemampuan pencarian pada modul admin Sales dan Selling Out dengan dukungan "
                            "lookup relasi nama dan kode untuk grup, subgrup, item, serta perwakilan medis (MR, AM, RM).</p>"
                        ),
                    },
                    {
                        "feature_type": "security",
                        "title": "Security Email Notification Polish & QR Compatibility",
                        "title_en": "Security Email Notification Polish & QR Compatibility",
                        "title_ind": "Penyempurnaan Email Notifikasi Keamanan & Kompatibilitas QR",
                        "order": 4,
                        "description": (
                            "<p>Finalized security notification email layout with brand header logo, "
                            "Outlook desktop compatibility, and improved TOTP QR generation pipeline.</p>"
                        ),
                        "description_en": (
                            "<p>Finalized security notification email layout with brand header logo, "
                            "Outlook desktop compatibility, and improved TOTP QR generation pipeline.</p>"
                        ),
                        "description_ind": (
                            "<p>Penyempurnaan tata letak email notifikasi keamanan dengan logo resmi HiveForest, "
                            "kompatibilitas penuh klien Outlook, serta optimalisasi pembuatan QR code TOTP.</p>"
                        ),
                    },
                ],
            },
            {
                "version_number": "11.12",
                "release_date": date(2026, 10, 6),
                "title": "alpha",
                "title_en": "Console Access: Users, Roles & Groups",
                "title_ind": "Akses Konsol: Pengguna, Peran & Grup",
                "description": "<p>A new Console Access area for managing users, roles and work groups, with export/import, Indonesian translation and activity logging, plus Hospital Sales Dashboard filter fixes.</p>",
                "description_en": "<p>A new Console Access area for managing users, roles and work groups, with export/import, Indonesian translation and activity logging, plus Hospital Sales Dashboard filter fixes.</p>",
                "description_ind": "<p>Area Akses Konsol baru untuk mengelola pengguna, peran, dan grup kerja, dilengkapi ekspor/impor, terjemahan Bahasa Indonesia, dan log aktivitas, serta perbaikan filter Dasbor Penjualan Rumah Sakit.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Console Access: Users, Roles & Groups",
                        "title_en": "Console Access: Users, Roles & Groups",
                        "title_ind": "Akses Konsol: Pengguna, Peran & Grup",
                        "order": 1,
                        "description": "<p>Manage user accounts, roles and work groups from one console, with tabbed detail pages, quick-create popups and a member manager on each group.</p>",
                        "description_en": "<p>Manage user accounts, roles and work groups from one console, with tabbed detail pages, quick-create popups and a member manager on each group.</p>",
                        "description_ind": "<p>Kelola akun pengguna, peran, dan grup kerja dari satu konsol, dengan halaman detail bertab, popup buat cepat, dan pengelola anggota di setiap grup.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Export & Import for Users, Roles and Groups",
                        "title_en": "Export & Import for Users, Roles and Groups",
                        "title_ind": "Ekspor & Impor Pengguna, Peran, dan Grup",
                        "order": 2,
                        "description": "<p>Export the current list view to CSV, Excel or PDF, and import users, roles or groups in bulk from an Excel/CSV template. Rows are validated first and nothing is saved if any row is invalid.</p>",
                        "description_en": "<p>Export the current list view to CSV, Excel or PDF, and import users, roles or groups in bulk from an Excel/CSV template. Rows are validated first and nothing is saved if any row is invalid.</p>",
                        "description_ind": "<p>Ekspor tampilan daftar saat ini ke CSV, Excel, atau PDF, dan impor pengguna, peran, atau grup secara massal dari templat Excel/CSV. Setiap baris divalidasi terlebih dahulu dan tidak ada data yang disimpan jika ada baris yang tidak valid.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Indonesian Translation for Console Access",
                        "title_en": "Indonesian Translation for Console Access",
                        "title_ind": "Terjemahan Bahasa Indonesia untuk Akses Konsol",
                        "order": 3,
                        "description": "<p>All Console Access pages, popups and messages are available in Indonesian and can be edited in the Translation Admin under the Console Access module.</p>",
                        "description_en": "<p>All Console Access pages, popups and messages are available in Indonesian and can be edited in the Translation Admin under the Console Access module.</p>",
                        "description_ind": "<p>Seluruh halaman, popup, dan pesan Akses Konsol tersedia dalam Bahasa Indonesia dan dapat diubah melalui Translation Admin pada modul Console Access.</p>",
                    },
                    {
                        "feature_type": "security",
                        "title": "Activity Log for Console Access",
                        "title_en": "Activity Log for Console Access",
                        "title_ind": "Log Aktivitas Akses Konsol",
                        "order": 4,
                        "description": "<p>Creating, editing, deleting, activating, exporting and importing users, roles and groups is recorded in the System Log with the before and after values.</p>",
                        "description_en": "<p>Creating, editing, deleting, activating, exporting and importing users, roles and groups is recorded in the System Log with the before and after values.</p>",
                        "description_ind": "<p>Pembuatan, pengubahan, penghapusan, aktivasi, ekspor, dan impor pengguna, peran, dan grup dicatat di System Log beserta nilai sebelum dan sesudahnya.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Hospital Sales Dashboard Chart Filters",
                        "title_en": "Hospital Sales Dashboard Chart Filters",
                        "title_ind": "Filter Grafik Dasbor Penjualan Rumah Sakit",
                        "order": 5,
                        "description": "<p>The Years filters on the Hospital Sales Dashboard charts now apply after switching the Business filter, and the filter buttons are translated.</p>",
                        "description_en": "<p>The Years filters on the Hospital Sales Dashboard charts now apply after switching the Business filter, and the filter buttons are translated.</p>",
                        "description_ind": "<p>Filter Tahun pada grafik Dasbor Penjualan Rumah Sakit kini diterapkan setelah filter Bisnis diganti, dan tombol filter telah diterjemahkan.</p>",
                    },
                ],
            },
            {
                "version_number": "11.16",
                "release_date": date(2026, 10, 8),
                "title": "alpha",
                "title_en": "Organization Management Console",
                "title_ind": "Konsol Manajemen Organisasi",
                "description": "<p>A new Organization Management console under Human Capital for organizations, positions, employees and assignments, with a redesigned organogram that updates itself when the structure changes. The existing pages and organogram stay available.</p>",
                "description_en": "<p>A new Organization Management console under Human Capital for organizations, positions, employees and assignments, with a redesigned organogram that updates itself when the structure changes. The existing pages and organogram stay available.</p>",
                "description_ind": "<p>Konsol Manajemen Organisasi baru di Human Capital untuk organisasi, posisi, karyawan, dan penugasan, dengan organogram baru yang memperbarui dirinya sendiri saat struktur berubah. Halaman dan organogram yang lama tetap tersedia.</p>",
                "is_current": False,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "new",
                        "title": "Organization Management Console",
                        "title_en": "Organization Management Console",
                        "title_ind": "Konsol Manajemen Organisasi",
                        "order": 1,
                        "description": "<p>Organization, Position, Employee and Assignment tabs in one console, each with KPI cards, search, filters, export (CSV, Excel, PDF) and detail pages showing holders, reporting lines and assignment history.</p>",
                        "description_en": "<p>Organization, Position, Employee and Assignment tabs in one console, each with KPI cards, search, filters, export (CSV, Excel, PDF) and detail pages showing holders, reporting lines and assignment history.</p>",
                        "description_ind": "<p>Tab Organisasi, Posisi, Karyawan, dan Penugasan dalam satu konsol, masing-masing dengan kartu KPI, pencarian, filter, ekspor (CSV, Excel, PDF), serta halaman detail yang menampilkan pemegang, garis pelaporan, dan riwayat penugasan.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Live Organogram",
                        "title_en": "Live Organogram",
                        "title_ind": "Organogram Langsung",
                        "order": 2,
                        "description": "<p>A redesigned organogram with zoom, find, a side panel for each position and in-place assign, replace, relocate and mark-vacant actions. It redraws itself within about 30 seconds when an organization, position, employee or assignment changes.</p>",
                        "description_en": "<p>A redesigned organogram with zoom, find, a side panel for each position and in-place assign, replace, relocate and mark-vacant actions. It redraws itself within about 30 seconds when an organization, position, employee or assignment changes.</p>",
                        "description_ind": "<p>Organogram baru dengan zoom, pencarian, panel samping untuk setiap posisi, serta aksi tugaskan, ganti, pindahkan, dan tandai kosong langsung di bagan. Bagan diperbarui sendiri dalam sekitar 30 detik saat organisasi, posisi, karyawan, atau penugasan berubah.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Safer Assignments and Employee Creation",
                        "title_en": "Safer Assignments and Employee Creation",
                        "title_ind": "Penugasan dan Pembuatan Karyawan yang Lebih Aman",
                        "order": 3,
                        "description": "<p>Assigning someone to a position that already has a holder replaces them by default (their assignment ends the day before the new one starts), with an option to keep them and add another holder instead. New employees need a unique email so their login can be created.</p>",
                        "description_en": "<p>Assigning someone to a position that already has a holder replaces them by default (their assignment ends the day before the new one starts), with an option to keep them and add another holder instead. New employees need a unique email so their login can be created.</p>",
                        "description_ind": "<p>Menugaskan seseorang ke posisi yang sudah memiliki pemegang kini menggantikan pemegang tersebut secara bawaan (penugasannya berakhir sehari sebelum penugasan baru dimulai), dengan pilihan untuk mempertahankannya dan menambah pemegang lain. Karyawan baru memerlukan email unik agar login-nya dapat dibuat.</p>",
                    },
                    {
                        "feature_type": "security",
                        "title": "Activity Log and Translation for Organization Management",
                        "title_en": "Activity Log and Translation for Organization Management",
                        "title_ind": "Log Aktivitas dan Terjemahan Manajemen Organisasi",
                        "order": 4,
                        "description": "<p>Every page view, save, delete and export in the console is recorded in the System Log, every page requires sign-in, and all labels are available in Indonesian.</p>",
                        "description_en": "<p>Every page view, save, delete and export in the console is recorded in the System Log, every page requires sign-in, and all labels are available in Indonesian.</p>",
                        "description_ind": "<p>Setiap tampilan halaman, penyimpanan, penghapusan, dan ekspor di konsol dicatat di System Log, setiap halaman memerlukan login, dan semua label tersedia dalam Bahasa Indonesia.</p>",
                    },
                    {
                        "feature_type": "new",
                        "title": "Employee Track Record",
                        "title_en": "Employee Track Record",
                        "title_ind": "Riwayat Karier Karyawan",
                        "order": 5,
                        "description": "<p>Every assignment records its movement type (join, rejoin, promotion, demotion, relocation, mutation), employment status (probation, permanent, contract, outsourced, internship) and, when the employee leaves, the termination reason. The type is suggested automatically from the previous assignment (promotion or demotion first, then relocation, then mutation), and each employee page shows the full track record.</p>",
                        "description_en": "<p>Every assignment records its movement type (join, rejoin, promotion, demotion, relocation, mutation), employment status (probation, permanent, contract, outsourced, internship) and, when the employee leaves, the termination reason. The type is suggested automatically from the previous assignment (promotion or demotion first, then relocation, then mutation), and each employee page shows the full track record.</p>",
                        "description_ind": "<p>Setiap penugasan mencatat jenis pergerakan (bergabung, bergabung kembali, promosi, demosi, relokasi, mutasi), status kepegawaian (masa percobaan, tetap, kontrak, alih daya, magang) dan, saat karyawan keluar, alasan pemberhentian. Jenis pergerakan disarankan otomatis dari penugasan sebelumnya (promosi atau demosi terlebih dahulu, lalu relokasi, lalu mutasi), dan setiap halaman karyawan menampilkan riwayat karier lengkap.</p>",
                    },
                    {
                        "feature_type": "security",
                        "title": "Access Checks for User Access and Organization Management",
                        "title_en": "Access Checks for User Access and Organization Management",
                        "title_ind": "Pemeriksaan Akses untuk Akses Pengguna dan Manajemen Organisasi",
                        "order": 6,
                        "description": "<p>User Access pages are now limited to staff and Organization Management pages to users who have its menu, even when the address is typed directly. Deleted or inactive roles and inactive work groups no longer grant access, sidebar changes apply right after a role, group or user is saved, admins can't delete or deactivate their own account or change a superuser unless they are one, and passwords set by an admin must meet the password rules. New employee logins get a random first-login password (like User Access) instead of a shared default one.</p>",
                        "description_en": "<p>User Access pages are now limited to staff and Organization Management pages to users who have its menu, even when the address is typed directly. Deleted or inactive roles and inactive work groups no longer grant access, sidebar changes apply right after a role, group or user is saved, admins can't delete or deactivate their own account or change a superuser unless they are one, and passwords set by an admin must meet the password rules. New employee logins get a random first-login password (like User Access) instead of a shared default one.</p>",
                        "description_ind": "<p>Halaman Akses Pengguna kini hanya untuk staf dan halaman Manajemen Organisasi hanya untuk pengguna yang memiliki menunya, meskipun alamatnya diketik langsung. Peran yang dihapus atau tidak aktif dan grup kerja yang tidak aktif tidak lagi memberi akses, perubahan sidebar langsung berlaku setelah peran, grup, atau pengguna disimpan, admin tidak dapat menghapus atau menonaktifkan akunnya sendiri atau mengubah superuser kecuali dirinya superuser, dan kata sandi yang diatur admin harus memenuhi aturan kata sandi. Login karyawan baru mendapat kata sandi awal acak (seperti Akses Pengguna), bukan kata sandi bawaan yang sama.</p>",
                    },
                    {
                        "feature_type": "bugfix",
                        "title": "Organization Management Fixes",
                        "title_en": "Organization Management Fixes",
                        "title_ind": "Perbaikan Manajemen Organisasi",
                        "order": 7,
                        "description": "<p>Organizations, positions and employees that still have sub-organizations, positions, holders or a current seat can't be deleted until those are moved or ended, so nothing is left orphaned. The Ended filter and card now include inactive assignments, matching their badge, and an assignment's code and name are shown as filled in automatically instead of being editable and then overwritten. Related records now follow every change: deactivating an employee, giving them a last working day or closing an assignment with a leaving reason ends their seats and switches their login off (a future last day is finished by the daily close_leavers command), reactivating switches it back on, renaming a position or employee updates the copied names on assignments and the login, an email change moves to the login, organizations and positions in use can't be deactivated, and nothing can be placed under itself.</p>",
                        "description_en": "<p>Organizations, positions and employees that still have sub-organizations, positions, holders or a current seat can't be deleted until those are moved or ended, so nothing is left orphaned. The Ended filter and card now include inactive assignments, matching their badge, and an assignment's code and name are shown as filled in automatically instead of being editable and then overwritten. Related records now follow every change: deactivating an employee, giving them a last working day or closing an assignment with a leaving reason ends their seats and switches their login off (a future last day is finished by the daily close_leavers command), reactivating switches it back on, renaming a position or employee updates the copied names on assignments and the login, an email change moves to the login, organizations and positions in use can't be deactivated, and nothing can be placed under itself.</p>",
                        "description_ind": "<p>Organisasi, posisi, dan karyawan yang masih memiliki sub-organisasi, posisi, pemegang, atau jabatan aktif tidak dapat dihapus sebelum semuanya dipindahkan atau diakhiri, sehingga tidak ada data yang tertinggal. Filter dan kartu Berakhir kini juga mencakup penugasan tidak aktif sesuai lencananya, dan kode serta nama penugasan ditampilkan sebagai terisi otomatis, bukan dapat diubah lalu tertimpa. Data terkait kini ikut diperbarui: menonaktifkan karyawan, mengisi hari kerja terakhir, atau menutup penugasan dengan alasan keluar akan mengakhiri posisinya dan menonaktifkan login-nya (hari terakhir di masa depan diselesaikan oleh perintah harian close_leavers), mengaktifkan kembali akan menyalakan login-nya, mengganti nama posisi atau karyawan memperbarui nama di penugasan dan login, perubahan email ikut ke login, organisasi dan posisi yang masih dipakai tidak dapat dinonaktifkan, dan tidak ada yang dapat ditempatkan di bawah dirinya sendiri.</p>",
                    },
                ],
            },
            {
                "version_number": "12.1-alpha",
                "release_date": date(2026, 10, 21),
                "title": "alpha",
                "title_en": "Distributor Order & Purchase Order Standardization",
                "title_ind": "Standardisasi Distributor Order & Purchase Order",
                "description": "<p>Standardized the Distributor Order and Purchase Order modules with unified master container layout, 4-tile KPI summary strip, responsive flush filter bar, search-enabled responsive Select2 dropdowns on Add and Edit forms, dynamic formset handling, and streamlined edit workflow.</p>",
                "description_en": "<p>Standardized the Distributor Order and Purchase Order modules with unified master container layout, 4-tile KPI summary strip, responsive flush filter bar, search-enabled responsive Select2 dropdowns on Add and Edit forms, dynamic formset handling, and streamlined edit workflow.</p>",
                "description_ind": "<p>Standardisasi modul Distributor Order dan Purchase Order dengan tata letak master container terpadu, ringkasan KPI 4-kartu, bilah filter responsif selaras, dropdown Select2 responsif dengan pencarian instan pada formulir Tambah dan Ubah, penanganan formset dinamis, serta alur edit yang lebih ringkas.</p>",
                "is_current": True,
                "is_major_release": False,
                "features": [
                    {
                        "feature_type": "improvement",
                        "title": "Unified Master Layout for Distributor Orders",
                        "title_en": "Unified Master Layout for Distributor Orders",
                        "title_ind": "Tata Letak Master Terpadu untuk Distributor Orders",
                        "order": 1,
                        "description": "<p>Replicated the golden standard layout from Purchase Orders onto Distributor Orders, featuring horizontal 100% flush container alignment, 4-tile KPI summary strip, responsive filter bar with Select2 dropdowns, non-orderable column fixes, and modern blue pill DataTables pagination.</p>",
                        "description_en": "<p>Replicated the golden standard layout from Purchase Orders onto Distributor Orders, featuring horizontal 100% flush container alignment, 4-tile KPI summary strip, responsive filter bar with Select2 dropdowns, non-orderable column fixes, and modern blue pill DataTables pagination.</p>",
                        "description_ind": "<p>Menerapkan standar acuan tata letak Purchase Orders pada Distributor Orders, mencakup keselarasan 100% horizontal container, ringkasan KPI 4-kartu, bilah filter responsif dengan dropdown Select2, perbaikan kolom non-orderable, dan paginasi DataTables blue pill modern.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Searchable & Responsive Form Selectlists",
                        "title_en": "Searchable & Responsive Form Selectlists",
                        "title_ind": "Dropdown Formulir Responsif & Dapat Dicari",
                        "order": 2,
                        "description": "<p>Enabled instant search and 100% responsive width across all data-heavy dropdowns (Distributor, Branch, Order Type, Item Group, and Product Item) on both Add and Edit order forms, including AJAX-driven branch/order-type updates and dynamic formset line additions.</p>",
                        "description_en": "<p>Enabled instant search and 100% responsive width across all data-heavy dropdowns (Distributor, Branch, Order Type, Item Group, and Product Item) on both Add and Edit order forms, including AJAX-driven branch/order-type updates and dynamic formset line additions.</p>",
                        "description_ind": "<p>Mengaktifkan pencarian instan dan lebar 100% responsif pada semua dropdown bermuatan data banyak (Distributor, Cabang, Tipe Pesanan, Grup Item, dan Item Produk) di formulir Tambah dan Ubah, termasuk pembaruan AJAX cabang/tipe dan penambahan baris formset dinamis.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Streamlined Order Edit Workflow",
                        "title_en": "Streamlined Order Edit Workflow",
                        "title_ind": "Penyederhanaan Alur Ubah Pesanan",
                        "order": 3,
                        "description": "<p>Removed redundant View buttons from both the header and footer of the Order Edit screen, focusing user action strictly on Back to List and Save Changes.</p>",
                        "description_en": "<p>Removed redundant View buttons from both the header and footer of the Order Edit screen, focusing user action strictly on Back to List and Save Changes.</p>",
                        "description_ind": "<p>Menghilangkan tombol View pada header dan footer halaman Ubah Pesanan agar pengguna lebih terarah pada aksi Kembali dan Simpan Perubahan.</p>",
                    },
                    {
                        "feature_type": "improvement",
                        "title": "Distributor Order Translations & Clean Formset Memory Management",
                        "title_en": "Distributor Order Translations & Clean Formset Memory Management",
                        "title_ind": "Terjemahan Distributor Order & Manajemen Memori Formset",
                        "order": 4,
                        "description": "<p>Updated bilingual English and Indonesian translations across all Distributor Order actions, and added proper Select2 destruction upon item row deletion to prevent DOM memory leaks.</p>",
                        "description_en": "<p>Updated bilingual English and Indonesian translations across all Distributor Order actions, and added proper Select2 destruction upon item row deletion to prevent DOM memory leaks.</p>",
                        "description_ind": "<p>Memperbarui terjemahan dwibahasa Inggris dan Indonesia untuk seluruh aksi Distributor Order, serta menerapkan pembersihan Select2 saat baris item dihapus untuk mencegah memory leak.</p>",
                    },
                ],
            },
        ]

        with transaction.atomic():
            if reset:
                self.stdout.write("Resetting all AppVersion and VersionFeature records...")
                VersionFeature.objects.all().delete()
                AppVersion.objects.all().delete()

            created_versions = 0
            updated_versions = 0
            created_features = 0
            updated_features = 0

            # Seed in chronological order (earliest first, latest last)
            for vdata in reversed(versions_data):
                features = vdata.pop("features", [])
                vnum = vdata["version_number"]
                # Generate unique slug converting dots to dashes: e.g. 1.10 -> version-1-10, 11.0 -> version-11-0
                v_slug_clean = f"version-{vnum.replace('.', '-')}"

                v_title = vdata["title"]
                v_desc = vdata["description"]
                app_version, created = AppVersion.objects.update_or_create(
                    version_number=vnum,
                    defaults={
                        "name": f"{vnum}-{v_title}",
                        "release_date": vdata["release_date"],
                        "title": v_title,
                        "title_en": vdata.get("title_en", v_title),
                        "title_ind": vdata.get("title_ind", v_title),
                        "description": v_desc,
                        "description_en": vdata.get("description_en", v_desc),
                        "description_ind": vdata.get("description_ind", v_desc),
                        "is_current": vdata["is_current"],
                        "is_major_release": vdata["is_major_release"],
                        "status": 1,
                        "slug": v_slug_clean,
                    },
                )
                if created:
                    created_versions += 1
                else:
                    updated_versions += 1

                for f_item in features:
                    f_order = f_item.get("order", 0)
                    f_title = f_item["title"]
                    f_desc = f_item["description"]
                    f_slug = slugify(f"v{vnum.replace('.', '-')}-{f_order}-{f_title}")[:50]

                    _feat, f_created = VersionFeature.objects.update_or_create(
                        version=app_version,
                        order=f_order,
                        defaults={
                            "name": f"{vnum} - {f_title}",
                            "feature_type": f_item["feature_type"],
                            "title": f_title,
                            "title_en": f_item.get("title_en", f_title),
                            "title_ind": f_item.get("title_ind", f_title),
                            "description": f_desc,
                            "description_en": f_item.get("description_en", f_desc),
                            "description_ind": f_item.get("description_ind", f_desc),
                            "status": 1,
                            "slug": f_slug,
                        },
                    )
                    if f_created:
                        created_features += 1
                    else:
                        updated_features += 1

            # Ensure current version is strictly single (11.10)
            current_v = AppVersion.objects.filter(is_current=True).order_by("-release_date", "-id").first()
            if current_v:
                AppVersion.objects.exclude(pk=current_v.pk).filter(is_current=True).update(is_current=False)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeding completed successfully!\n"
                f"- Versions: {created_versions} created, {updated_versions} updated (Total in DB: {AppVersion.objects.count()})\n"
                f"- Features: {created_features} created, {updated_features} updated (Total in DB: {VersionFeature.objects.count()})\n"
                f"- Current Active Version: {current_v.version_number if current_v else 'N/A'}"
            )
        )
