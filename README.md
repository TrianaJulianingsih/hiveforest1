# HiveForest
# -------------------- #
## Migration Files DEV
- DEV
```
    python manage.py makemigrations 'nama_module'
    python manage.py migrate
```

- PROD
```
    python manage.py migrate 
```



# -------------------- #
## Menu Highlight
- Admin: 
- User: 



# -------------------- #
## CronJob
- Mengedit Cron Table: `crontab -e`.
Perintah ini digunakan untuk membuka editor konfigurasi cron milik user saat ini.
Saat pertama kali dijalankan, sistem akan meminta memilih editor:
```
  pilih 1
  1. /bin/nano
  2. /usr/bin/vim.basic
```
Disarankan memilih nano (opsi 1) karena lebih mudah digunakan, terutama untuk pemula.

- Memberikan Hak Eksekusi pada Script: `chmod +x /home/it/script.sh`. 
Perintah ini memberikan izin execute pada file script.sh agar bisa dijalankan oleh cron.

- Mengecek Cron yang Terdaftar: `crontab -l`. 
Digunakan untuk menampilkan daftar CronJob yang sudah terdaftar pada user tersebut, memastikan konfigurasi cron sudah tersimpan dengan benar.

- Mengecek Status Service Cron: `systemctl status cron`. 
Perintah ini untuk memastikan service cron dalam keadaan aktif dan berjalan.

- Menjalankan Service Cron: `sudo systemctl start cron`. 
Digunakan untuk menjalankan service cron jika belum aktif.

- Mengaktifkan Cron Saat Booting: `sudo systemctl enable cron`. 
Perintah ini memastikan service cron otomatis berjalan setiap kali server atau sistem direstart.

- Monitoring Log Cron (Real-time): `sudo tail -f /var/log/syslog`. 
Digunakan untuk melihat log sistem secara real-time, termasuk aktivitas cron yang sedang berjalan.

- Memfilter Log Cron: `grep CRON /var/log/syslog`. 
Perintah ini digunakan untuk menampilkan hanya log yang berhubungan dengan cron, sehingga lebih mudah untuk troubleshooting jika terjadi error.



# -------------------- #
## HF-1 | HF-System | System Functions
- HF-6 | Forgot Password function
- HF-7 | Periodic Password Change function
- HF-8 | Forced Password Change function
- HF-X | Master Password Policy
- Include Translation From DB
- Query Translation
```
INSERT INTO base_translation_module (code, name, status, cat, deleted)
VALUES ('password_policy', 'Password Policy', 1, NOW(), FALSE)
ON CONFLICT (code) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'min_length_label',
    'Minimum Password Length',
    'Minimum Password Length',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'max_length_label',
    'Maximum Password Length',
    'Maximum Password Length',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_lowercase_label',
    'Require Lowercase Letter',
    'Require Lowercase Letter',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_uppercase_label',
    'Require Uppercase Letter',
    'Require Uppercase Letter',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_number_label',
    'Require Number',
    'Require Number',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_special_label',
    'Require Special Character',
    'Require Special Character',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_space_label',
    'Require Space Character',
    'Require Space Character',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

-- Error messages
INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'min_length_error',
    'Min Length Error',
    'Password must be at least %(min)d characters.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'max_length_error',
    'Max Length Error',
    'Password must be at most %(max)d characters.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_lowercase_error',
    'Require Lowercase Error',
    'Password must contain a lowercase letter.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_uppercase_error',
    'Require Uppercase Error',
    'Password must contain an uppercase letter.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_number_error',
    'Require Number Error',
    'Password must contain a number.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_special_error',
    'Require Special Error',
    'Password must contain a special character.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

INSERT INTO base_translation_key
(module_id, key, name, default_value, status, cat, deleted, cby_id)
SELECT
    id,
    'require_space_error',
    'Require Space Error',
    'Password must contain a space character.',
    1,
    now(),
    false,
    1
FROM base_translation_module
WHERE code = 'password_policy'
ON CONFLICT (module_id, key) DO NOTHING;

-- Minimum Length
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Minimum Password Length', 1, NOW(), FALSE, 'min_length_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='min_length_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Panjang Minimum Kata Sandi', 1, NOW(), FALSE, 'min_length_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='min_length_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Maximum Length
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Maximum Password Length', 1, NOW(), FALSE, 'max_length_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='max_length_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Panjang Maksimum Kata Sandi', 1, NOW(), FALSE, 'max_length_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='max_length_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Require Lowercase
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Require Lowercase Letter', 1, NOW(), FALSE, 'require_lowercase_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_lowercase_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Wajib Huruf Kecil', 1, NOW(), FALSE, 'require_lowercase_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_lowercase_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Require Uppercase
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Require Uppercase Letter', 1, NOW(), FALSE, 'require_uppercase_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_uppercase_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Wajib Huruf Kapital', 1, NOW(), FALSE, 'require_uppercase_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_uppercase_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Require Number
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Require Number', 1, NOW(), FALSE, 'require_number_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_number_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Wajib Angka', 1, NOW(), FALSE, 'require_number_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_number_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Require Special Character
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Require Special Character', 1, NOW(), FALSE, 'require_special_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_special_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Wajib Karakter Khusus', 1, NOW(), FALSE, 'require_special_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_special_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Require Space
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Require Space Character', 1, NOW(), FALSE, 'require_space_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_space_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Wajib Karakter Spasi', 1, NOW(), FALSE, 'require_space_label'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_space_label'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Min Length Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must be at least %(min)d characters.', 1, NOW(), FALSE, 'min_length_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='min_length_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi minimal harus terdiri dari %(min)d karakter.', 1, NOW(), FALSE, 'min_length_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='min_length_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Max Length Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must be at most %(max)d characters.', 1, NOW(), FALSE, 'max_length_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='max_length_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi maksimal terdiri dari %(max)d karakter.', 1, NOW(), FALSE, 'max_length_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='max_length_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Lowercase Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must contain a lowercase letter.', 1, NOW(), FALSE, 'require_lowercase_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_lowercase_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi harus mengandung huruf kecil.', 1, NOW(), FALSE, 'require_lowercase_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_lowercase_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Uppercase Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must contain an uppercase letter.', 1, NOW(), FALSE, 'require_uppercase_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_uppercase_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi harus mengandung huruf kapital.', 1, NOW(), FALSE, 'require_uppercase_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_uppercase_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Number Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must contain a number.', 1, NOW(), FALSE, 'require_number_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_number_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi harus mengandung angka.', 1, NOW(), FALSE, 'require_number_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_number_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Special Character Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must contain a special character.', 1, NOW(), FALSE, 'require_special_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_special_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi harus mengandung karakter khusus.', 1, NOW(), FALSE, 'require_special_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_special_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

-- Space Error
INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'en', 'Password must contain a space character.', 1, NOW(), FALSE, 'require_space_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_space_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;

INSERT INTO base_translation
(translation_key_id, language, value, status, cat, deleted, name)
SELECT tk.id, 'id', 'Kata sandi harus mengandung karakter spasi.', 1, NOW(), FALSE, 'require_space_error'
FROM base_translation_key tk
JOIN base_translation_module m ON tk.module_id = m.id
WHERE m.code='password_policy' AND tk.key='require_space_error'
ON CONFLICT (translation_key_id, language) DO NOTHING;
```



# -------------------- #
## HF-5 | HF-Sales | Selling Out Module
- HF-10 | MUP Selling Out raw data auto import
- HF-28 | APL Selling Out raw data auto import

### Server Scheduler Configuration
- Edit Crontab
```bash
    crontab -e
```

- Add Scheduler Entries
```bash
    # RawMUSO import start 07:15-22:15 everyday
    15 7,10,13,16,19,22 * * * TZ=Asia/Jakarta docker exec app python3 /app/manage.py load_rawmuso_do --cby 32 >> /var/log/hiveforest/rawmuso_import.log 2>&1
    # RawAPLSO import every 8:15am
    15 8 * * * TZ=Asia/Jakarta docker exec app python3 /app/manage.py load_rawaplso_do --cby 32 >> /var/log/hiveforest/rawaplso_import.log 2>&1
```

- Set Execution Permission
```bash
    chmod +x /usr/local/bin/lock_run.sh
```



# -------------------- #
## HF-40 | HF-Sales | Territory Management Module
- HF-23 | Region Matrix UI
- HF-30 | Area Matrix UI
- HF-31 | Territory Matrix



# -------------------- #
## HF-63 | HF-BOM | 2. Sub Distributor Module
### HF-64 | Sub Distributor Model & Function
#### Features
- View Sub-Distributor list
- Add Sub-Distributors
- Enable / Disable Sub-Distributors
- Search and filter data
- Export data to CSV / Excel



# -------------------- #
## HF-24 | HF-BOM | 1. Distributor Stock Module
### HF-70 | Backend Development (Model, Function, etc.)
#### Features
- Auto Update Branch Stock Data include CRUD
- View Report Branch Stock Summary
- Export data to CSV / Excel

### Server Scheduler Configuration
- Edit Crontab
```bash
    crontab -e
```

- Add Scheduler Entries
```bash
    # Auto Update Branch Stock Data every 7am
    0 7 * * * TZ=Asia/Jakarta docker exec app python3 /app/manage.py aggregate_branchstock --days 3 >> /var/log/hiveforest/aggregate_branchstock.log 2>&1
```

- Set Execution Permission
```bash
    chmod +x /usr/local/bin/lock_run.sh
```

### Query Update Data
```
    UPDATE supplychain_stdistdaily s
    SET branch_id = di.id
    FROM supplychain_branch di
    WHERE s.distributor_id = di.distributor_id
    and s.kd_cab = di.code
    AND s.branch_id IS NULL;
```

### Seeder Run
```
python manage.py seed_branch_stock_summary_menu_and_translations
```



# -------------------- #
## HF-99 | HF-BOM | Bugfix Stock Daily Distributor
- Add Scheduler Entries
```bash
    # Sync MUP Stock every 6am 9am
    0 6,9 * * * TZ=Asia/Jakarta docker exec app python3 /app/manage.py sync_stocks --cby 32 >> /var/log/hiveforest/sync_stocks.log 2>&1
```

- Query Update Data
```
    UPDATE supplychain_stdistdaily s
    SET distributoritem_id = di.id
    FROM supplychain_distributoritem di
    WHERE s.kd_prod = di.code
    AND s.distributoritem_id IS NULL;
```



# -------------------- #
## HF-463 | HF-Base | MFA Authenticator
### Insert profil baru bagi user aktif yang belum memiliki baris data di tabel base_user_authentication:
```
INSERT INTO base_user_authentication (
    user_id, 
    authentication_enabled, 
    allow_local_login, 
    allow_microsoft_login, 
    require_mfa, 
    authenticator_secret, 
    authenticator_confirmed, 
    created_at, 
    updated_at
)
SELECT 
    u.id, 
    TRUE, 
    TRUE, 
    TRUE, 
    TRUE, 
    '', 
    FALSE, 
    CURRENT_TIMESTAMP, 
    CURRENT_TIMESTAMP
FROM auth_user u
LEFT JOIN base_user_authentication ua ON u.id = ua.user_id
WHERE u.is_active = TRUE AND ua.id IS NULL;
```



# -------------------- #
### Update semua profil milik user aktif agar wajib menggunakan MFA:
```
UPDATE base_user_authentication 
SET require_mfa = TRUE 
WHERE user_id IN (SELECT id FROM auth_user WHERE is_active = TRUE);
```



# -------------------- #
## IT-01 | Auto Fetch FTP to RawMUST
- Add Scheduler Entries
```bash
    # Stock FTP (MUP ST) auto-fetch harian 23:00 -> download ZIP, DBF->CSV, import ke RawMUST
    0 23 * * * TZ=Asia/Jakarta docker exec app python3 /app/manage.py fetch_stftp --cby 32 >>/var/log/hiveforest/fetch_stftp.log 2>&1
```

## IT-02 | Auto Reconciliation Check Selling Out
- Add Scheduler Entries
```bash
    # Recon selling out (do -> rawmuso -> sellingout) harian 23:30, setelah import terakhir 22:15
    30 23 * * * TZ=Asia/Jakarta docker exec app python3 /app/manage.py check_so_reconciliation --quiet >> /var/log/hiveforest/check_so_reconciliation.log 2>&1
```




# -------------------- #
## HF-CRM | Healthcare Professional (Doctor) Module
- Add Migrations
```bash
    python manage.py migrate crm 0030   # crm_doctor_active_name_idx    (Doctor list default ordering, ~280k rows)
    python manage.py migrate crm 0031   # crm_doctor_active_status_idx  (Active/Inactive stat cards)
    python manage.py migrate crm 0032   # seeds hcp_list/hcp_analytics translations (EN+ID) and
                                         # renames the "HCP List"/"HCP Analytics" sidebar menu items
                                         # to "Doctor List"/"Doctor Analytics"
```
No manual SQL needed - migration 0032 is a data migration (`RunPython`, idempotent via `get_or_create`),
so `python manage.py migrate` seeds everything on its own. See
`apps/crm/migrations/0032_seed_hcp_translations_and_menu_labels.py` if you need to look up or edit
any of the seeded copy.


# -------------------- #
## HF-HR | Pro-Int | Sync Employee
### Eksekusi langsung
python manage.py sync_proint_employees --file data-employee.json

### Opsi simulasi / dry-run (tanpa simpan ke DB)
python manage.py sync_proint_employees --file data-employee.json --dry-run

### Opsi membatasi jumlah data (misal 50 data teratas)
python manage.py sync_proint_employees --file data-employee.json --limit 50

