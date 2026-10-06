"""Baca file Price List distributor (.xlsx) menjadi calon baris ItemPrice.

Bentuk file dari distributor adalah matriks lebar: satu baris per produk, satu
kolom per tanggal berlaku, dengan blok HJP dan HNA terpisah di kanan-kiri.
Tiap sheet mewakili satu sector (Regular, e-Catalog, Inhealth, dst).

Alurnya sengaja dipecah dua: `baca_pricelist()` hanya membaca dan mencocokkan
tanpa menyentuh database, lalu `simpan()` yang menulis. Dengan begitu hasilnya
bisa ditampilkan sebagai pratinjau dulu sebelum user menekan simpan.
"""

import hashlib
import io
import re
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from apps.finance.models.products_models import ItemPrice
from apps.sales.models.sales_models import SalesType
from apps.supplychain.models.distributions_models import DistributorItem

# openpyxl menolak seluruh workbook kalau ada satu definedName rusak. File dari
# distributor kerap punya print-title berisi #N/A, dan tanpa dibuang lebih dulu
# file itu tidak bisa dibuka sama sekali. definedName tidak memuat data harga,
# jadi aman dihapus dari salinan di memori.
RE_DEFINED_NAMES = re.compile(rb"<definedNames>.*?</definedNames>", re.S)

# Akhiran "(2)", "(OLD)" dan sejenisnya hanya penanda versi, bukan sector lain.
RE_AKHIRAN_KURUNG = re.compile(r"\s*\([^)]*\)\s*$")

# Hanya terima angka yang bentuknya tidak ambigu. String seperti "13.054,50"
# sengaja ditolak dan dilaporkan, daripada salah dibaca jadi 13054.50 atau
# 13.05450 tergantung tebakan pemisah ribuan.
RE_ANGKA = re.compile(r"^-?\d{1,3}(?:,\d{3})*(?:\.\d+)?$|^-?\d+(?:\.\d+)?$")

# Nama sheet -> nama SalesType di database. Sheet di luar daftar ini dilewati
# dan dilaporkan, bukan ditebak-tebak padanannya.
SHEET_KE_SALESTYPE = {
    "REGULAR": "Regular",
    "ECATALOG": "eCatalog",
    "INHEALTH": "Inhealth",
    "SPECIALPRICE": "Special Price",
    "KHUSUSTD": "Tender",
}

LABEL_HARGA = ("HJP", "HNA")

FORMAT_TANGGAL = (
    "%b %d, %y",
    "%b %d, %Y",
    "%d %b %y",
    "%d %b %Y",
    "%d-%b-%y",
    "%d-%b-%Y",
    "%d/%m/%Y",
    "%d/%m/%y",
    "%Y-%m-%d",
)

BATAS_CARI_HEADER = 30


@dataclass
class Masalah:
    sheet: str
    baris: object
    kode: str
    produk: str
    keterangan: str


@dataclass
class RingkasanSheet:
    nama: str
    salestype: str = ""
    baris_produk: int = 0
    siap: int = 0
    diperbarui: int = 0
    diganti: int = 0
    sudah_sama: int = 0
    dilewati: int = 0
    kode_pending: int = 0
    alasan_lewat: str = ""


@dataclass
class HasilBaca:
    siap: list = field(default_factory=list)
    perbarui: list = field(default_factory=list)
    ganti: list = field(default_factory=list)
    masalah: list = field(default_factory=list)
    sheet: list = field(default_factory=list)

    @property
    def total_siap(self):
        return len(self.siap) + len(self.perbarui) + len(self.ganti)

    @property
    def total_baru(self):
        return len(self.siap)

    @property
    def total_diperbarui(self):
        return len(self.perbarui)

    @property
    def total_diganti(self):
        return len(self.ganti)

    @property
    def total_masalah(self):
        return len(self.masalah)

    @property
    def total_sudah_sama(self):
        return sum(s.sudah_sama for s in self.sheet)


def _norm(nilai):
    """Teks tanpa spasi ganda, huruf besar. Untuk membandingkan label header."""
    if nilai is None:
        return ""
    return " ".join(str(nilai).split()).upper()


def _kunci_sheet(nama):
    return re.sub(r"[^A-Z0-9]", "", RE_AKHIRAN_KURUNG.sub("", str(nama)).upper())


def _ke_tanggal(nilai):
    if isinstance(nilai, datetime):
        return nilai.date()
    if isinstance(nilai, date):
        return nilai
    if not isinstance(nilai, str):
        return None
    teks = " ".join(nilai.split())
    for fmt in FORMAT_TANGGAL:
        try:
            return datetime.strptime(teks, fmt).date()
        except ValueError:
            continue
    return None


def _bulatkan_harga(angka):
    """Bulatkan ke 2 desimal, mengikuti presisi kolom hjp/hna.

    WAJIB dilakukan saat membaca, bukan hanya saat menyimpan. Kolomnya
    DecimalField(decimal_places=2), jadi angka seperti 18687.000000000002 —
    hasil rumus Excel yang lazim — akan dibulatkan oleh database saat ditulis.
    Kalau perbandingan "sama atau tidak" memakai angka mentah yang belum
    dibulatkan, baris itu selamanya dianggap berbeda dari isi database dan
    ikut terganti di setiap upload, padahal nilainya sebenarnya sama.
    """
    return angka.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _ke_desimal(nilai):
    """-> (angka, ada_isi, valid). Sel kosong bukan error, cuma tidak ada harga."""
    if nilai is None:
        return None, False, True
    if isinstance(nilai, bool):
        return None, True, False
    if isinstance(nilai, (int, float, Decimal)):
        try:
            return _bulatkan_harga(Decimal(str(nilai))), True, True
        except InvalidOperation:
            return None, True, False

    teks = str(nilai).strip().replace("\xa0", "").replace(" ", "")
    if not teks:
        return None, False, True
    if not RE_ANGKA.match(teks):
        return None, True, False
    try:
        return _bulatkan_harga(Decimal(teks.replace(",", ""))), True, True
    except InvalidOperation:
        return None, True, False


def buka_workbook(berkas):
    """Buka workbook, buang definedName rusak kalau ada."""
    from openpyxl import load_workbook

    if hasattr(berkas, "read"):
        isi = berkas.read()
    else:
        with open(berkas, "rb") as f:
            isi = f.read()

    asal = zipfile.ZipFile(io.BytesIO(isi))
    bersih = io.BytesIO()
    with zipfile.ZipFile(bersih, "w", zipfile.ZIP_DEFLATED) as tujuan:
        for info in asal.infolist():
            data = asal.read(info.filename)
            if info.filename == "xl/workbook.xml":
                data = RE_DEFINED_NAMES.sub(b"", data)
            tujuan.writestr(info.filename, data)
    bersih.seek(0)

    return load_workbook(bersih, data_only=True, read_only=False)


def _petakan_header(ws):
    """Cari baris header dan posisi tiap kolom.

    Baris header dikenali dari sel berisi "PRODUCTS", bukan dipatok nomor baris,
    karena tiap sheet punya tinggi judul yang berbeda.
    """
    baris_header = kol_nama = None
    for r in range(1, min(ws.max_row, BATAS_CARI_HEADER) + 1):
        for c in range(1, min(ws.max_column, 15) + 1):
            if _norm(ws.cell(r, c).value) == "PRODUCTS":
                baris_header, kol_nama = r, c
                break
        if baris_header:
            break

    if baris_header is None:
        return None

    kol_no = kol_kode = kol_package = None
    for c in range(1, ws.max_column + 1):
        label = _norm(ws.cell(baris_header, c).value)
        if not label:
            continue
        if kol_no is None and label == "NO":
            kol_no = c
        elif kol_kode is None and ("KODE" in label or "CODE" in label):
            kol_kode = c
        elif kol_package is None and "PACKAGE" in label:
            kol_package = c

    # Label HJP/HNA umumnya sel merge: hanya kolom pertama tiap blok yang berisi
    # teks, sisanya kosong. Jadi label diteruskan ke kanan sampai ketemu label
    # baru. Kolom non-harga tersaring belakangan lewat syarat tanggal.
    baris_tanggal = baris_header + 1
    kolom_harga = []
    tanggal_gagal = []
    label_berjalan = ""
    for c in range(1, ws.max_column + 1):
        label = _norm(ws.cell(baris_header, c).value)
        if label:
            label_berjalan = label
        if label_berjalan not in LABEL_HARGA:
            continue

        mentah = ws.cell(baris_tanggal, c).value
        tanggal = _ke_tanggal(mentah)
        if tanggal is None:
            # Kolom harga tanpa tanggal yang terbaca akan terlewat seluruhnya.
            # Dicatat supaya kehilangannya terlihat, bukan diam-diam hilang.
            if mentah is not None:
                tanggal_gagal.append((label_berjalan, mentah))
            continue
        kolom_harga.append((c, label_berjalan, tanggal))

    return {
        "baris_header": baris_header,
        "baris_tanggal": baris_tanggal,
        "kol_no": kol_no,
        "kol_nama": kol_nama,
        "kol_kode": kol_kode,
        "kol_package": kol_package,
        "kolom_harga": kolom_harga,
        "tanggal_gagal": tanggal_gagal,
    }


def _kode_itemprice(distributor, salestype, distitem, effective):
    """Sama persis dengan ItemPrice.save(), karena bulk_create melewati save()."""
    return (
        f"{distributor.code} {salestype.code} {distitem.code} "
        f"{effective.year}{effective.month:02d}{effective.day:02d}"
    )


def _kode_sementara(distributor, salestype, nama_produk, package, effective):
    """Kode stabil untuk harga yang belum memiliki DistributorItem."""
    identitas = "|".join(
        (
            str(distributor.pk),
            str(salestype.pk),
            _norm(nama_produk),
            _norm(package),
        )
    )
    ringkas = hashlib.sha1(identitas.encode("utf-8")).hexdigest()[:20].upper()
    return f"TMP-{ringkas}-{effective:%Y%m%d}"


def baca_pricelist(berkas, distributor):
    """Baca file dan cocokkan ke database. Tidak menulis apa pun."""
    hasil = HasilBaca()

    try:
        wb = buka_workbook(berkas)
    except Exception as exc:
        hasil.masalah.append(
            Masalah("", "", "", "", f"Cannot read file: {exc}")
        )
        return hasil

    salestype_per_nama = {
        _norm(st.name): st for st in SalesType.objects.filter(deleted=False)
    }

    # Satu kode item bisa muncul dua kali kalau data distributor kotor. Kode
    # ganda dibuang dari lookup supaya tidak ada yang tercocokkan ke item keliru.
    item_per_kode = {}
    kode_ganda = set()
    for item in DistributorItem.objects.filter(
        distributor=distributor, deleted=False
    ).select_related("product"):
        kunci = _norm(item.code)
        if not kunci:
            continue
        if kunci in item_per_kode:
            kode_ganda.add(kunci)
        item_per_kode[kunci] = item

    calon = {}  # kode ItemPrice -> dict entri
    bentrok_internal = set()

    for nama_sheet in wb.sheetnames:
        ringkas = RingkasanSheet(nama=nama_sheet)
        hasil.sheet.append(ringkas)

        nama_salestype = SHEET_KE_SALESTYPE.get(_kunci_sheet(nama_sheet))
        if nama_salestype is None:
            ringkas.alasan_lewat = "Unsupported sheet"
            continue

        salestype = salestype_per_nama.get(_norm(nama_salestype))
        if salestype is None:
            ringkas.alasan_lewat = f"Sales Type not found: {nama_salestype}"
            continue
        ringkas.salestype = str(salestype)

        try:
            ws = wb[nama_sheet]
            peta = _petakan_header(ws)
        except Exception as exc:
            ringkas.alasan_lewat = f"Cannot read sheet: {exc}"
            continue

        if peta is None:
            ringkas.alasan_lewat = "PRODUCTS header not found"
            continue
        for label, mentah in peta["tanggal_gagal"]:
            hasil.masalah.append(
                Masalah(
                    nama_sheet, peta["baris_tanggal"], "", "",
                    f"Invalid {label} date: {mentah!r}",
                )
            )

        if not peta["kolom_harga"]:
            ringkas.alasan_lewat = "No dated HJP/HNA columns"
            continue

        _baca_sheet(
            ws,
            peta,
            nama_sheet,
            salestype,
            distributor,
            item_per_kode,
            kode_ganda,
            calon,
            bentrok_internal,
            hasil,
            ringkas,
        )

    _bandingkan_database(calon, bentrok_internal, hasil)
    return hasil


def _baca_sheet(
    ws,
    peta,
    nama_sheet,
    salestype,
    distributor,
    item_per_kode,
    kode_ganda,
    calon,
    bentrok_internal,
    hasil,
    ringkas,
):
    kol_nama = peta["kol_nama"]
    kol_kode = peta["kol_kode"]
    kol_package = peta["kol_package"]
    kol_no = peta["kol_no"]

    for r in range(peta["baris_tanggal"] + 1, ws.max_row + 1):
        kode = _norm(ws.cell(r, kol_kode).value) if kol_kode else ""
        nama_produk = " ".join(str(ws.cell(r, kol_nama).value or "").split())
        package = (
            " ".join(str(ws.cell(r, kol_package).value or "").split())
            if kol_package
            else ""
        )

        # Baris pemisah subgroup (mis. "BS-500") punya teks di kolom PRODUCTS
        # tapi tidak punya nomor urut. Itu yang membedakannya dari baris produk
        # sungguhan yang kebetulan lupa diisi kodenya.
        bernomor = kol_no is None or _norm(ws.cell(r, kol_no).value) != ""

        if not nama_produk or not bernomor:
            continue

        ringkas.baris_produk += 1
        item = None

        if not kode:
            ringkas.kode_pending += 1
        elif kode in kode_ganda:
            ringkas.dilewati += 1
            hasil.masalah.append(
                Masalah(
                    nama_sheet, r, kode, nama_produk,
                    "Duplicate item code for this distributor",
                )
            )
            continue
        else:
            item = item_per_kode.get(kode)
            if item is None:
                ringkas.dilewati += 1
                hasil.masalah.append(
                    Masalah(
                        nama_sheet, r, kode, nama_produk,
                        "Item code not found for this distributor",
                    )
                )
                continue

        # Kumpulkan HJP dan HNA per tanggal lebih dulu, supaya satu tanggal
        # menghasilkan satu baris ItemPrice berisi keduanya.
        per_tanggal = {}
        for kolom, label, tanggal in peta["kolom_harga"]:
            angka, ada_isi, valid = _ke_desimal(ws.cell(r, kolom).value)
            if not ada_isi:
                continue
            if not valid:
                hasil.masalah.append(
                    Masalah(
                        nama_sheet, r, kode, nama_produk,
                        f"Invalid {label} for {tanggal:%d %b %Y}: "
                        f"{ws.cell(r, kolom).value!r}",
                    )
                )
                continue
            if angka is None or angka == 0:
                # Harga nol tidak pernah benar dan akan merusak hjpvalue kalau
                # ikut tersimpan, jadi diperlakukan seperti sel kosong.
                continue
            per_tanggal.setdefault(tanggal, {})[label] = angka

        for tanggal, harga in sorted(per_tanggal.items()):
            kode_sementara = _kode_sementara(
                distributor, salestype, nama_produk, package, tanggal
            )
            kode_ip = (
                _kode_itemprice(distributor, salestype, item, tanggal)
                if item is not None
                else kode_sementara
            )
            baru = {
                "kode": kode_ip,
                "kode_sementara": kode_sementara,
                "sheet": nama_sheet,
                "baris": r,
                "kode_item": item.code if item is not None else "",
                "produk": (
                    item.product.name
                    if item is not None and item.product
                    else nama_produk
                ),
                "nama_excel": nama_produk,
                "package": package,
                "salestype": salestype,
                "distitem": item,
                "effective": tanggal,
                "hjp": harga.get("HJP"),
                "hna": harga.get("HNA"),
            }

            lama = calon.get(kode_ip)
            if lama is None:
                calon[kode_ip] = baru
                continue

            if lama["hjp"] == baru["hjp"] and lama["hna"] == baru["hna"]:
                # Sheet versi lama dan versi baru memuat tanggal yang sama
                # dengan angka yang sama. Bukan konflik, cukup diabaikan.
                continue

            bentrok_internal.add(kode_ip)
            # Bentrok di dalam file itu sendiri, bukan dengan database. Tidak
            # bisa diganti seperti kasus database, karena tidak ada dasar untuk
            # memilih baris mana yang benar — file-nya sendiri yang harus
            # dibetulkan. Nomor baris pasangannya disebut supaya bisa dicari.
            asal = (
                f"row {lama['baris']} in this sheet"
                if lama["sheet"] == nama_sheet
                else f"row {lama['baris']} in sheet '{lama['sheet']}'"
            )
            hasil.masalah.append(
                Masalah(
                    nama_sheet, r, item.code if item is not None else "", baru["produk"],
                    f"Duplicate of {asal} with different values for "
                    f"{tanggal:%d %b %Y} "
                    f"(HJP {lama['hjp']} vs {baru['hjp']}, "
                    f"HNA {lama['hna']} vs {baru['hna']}) "
                    "— both skipped, fix the file",
                )
            )


def _bandingkan_database(calon, bentrok_internal, hasil):
    """Pisahkan harga baru, harga tetap, dan placeholder yang dilengkapi."""
    for kode_ip in bentrok_internal:
        calon.pop(kode_ip, None)

    # Satu file bisa menghasilkan ribuan kode; query IN dipotong supaya tidak
    # membengkak jadi satu statement raksasa.
    semua_kode = list(
        {
            kode
            for entri in calon.values()
            for kode in (entri["kode"], entri["kode_sementara"])
        }
    )
    sudah_ada = {}
    for awal in range(0, len(semua_kode), 1000):
        potongan = semua_kode[awal : awal + 1000]
        sudah_ada.update(
            {ip.code: ip for ip in ItemPrice.objects.filter(code__in=potongan)}
        )

    per_sheet = {r.nama: r for r in hasil.sheet}

    for kode_ip, entri in calon.items():
        lama = sudah_ada.get(kode_ip)
        if lama is None:
            sementara = sudah_ada.get(entri["kode_sementara"])
            if (
                entri["distitem"] is not None
                and sementara is not None
                and sementara.distitem_id is None
                and not sementara.deleted
            ):
                entri["instance"] = sementara
                hasil.perbarui.append(entri)
                continue

            hasil.siap.append(entri)
            continue

        if lama.hjp == entri["hjp"] and lama.hna == entri["hna"]:
            # Sudah tersimpan dengan angka yang sama. Bukan masalah, tapi tetap
            # dihitung: tanpa angka ini user tidak bisa membedakan "sudah ada,
            # aman" dari "tidak terbaca sama sekali".
            ringkas = per_sheet.get(entri["sheet"])
            if ringkas:
                ringkas.sudah_sama += 1
            continue

        # Angkanya berbeda: baris lama di-soft-delete dan diganti baris baru,
        # bukan ditimpa. ItemPrice itu tabel historis, jadi angka yang pernah
        # dipakai perhitungan harus tetap bisa ditelusuri.
        entri["lama"] = lama
        hasil.ganti.append(entri)

    for entri in hasil.siap:
        ringkas = per_sheet.get(entri["sheet"])
        if ringkas:
            ringkas.siap += 1

    for entri in hasil.perbarui:
        ringkas = per_sheet.get(entri["sheet"])
        if ringkas:
            ringkas.diperbarui += 1

    for entri in hasil.ganti:
        ringkas = per_sheet.get(entri["sheet"])
        if ringkas:
            ringkas.diganti += 1


def _beri_akhiran(teks, akhiran, maks):
    """Tempelkan akhiran tanpa melewati batas panjang kolom."""
    return f"{(teks or '')[: maks - len(akhiran)]}{akhiran}"


def _arsipkan_yang_diganti(entri_ganti, user, waktu):
    """Siapkan baris lama untuk di-soft-delete supaya bisa digantikan.

    `code` dan `slug` ikut diubah, dan itu wajib bukan kosmetik: keduanya
    `unique`, jadi selama baris lama masih memegang kode yang sama, baris
    penggantinya akan ditolak constraint. Soft delete tidak mengosongkan kolom
    itu karena barisnya memang tetap ada di tabel.

    `status` SENGAJA tidak disentuh — filter `status=1` di sisi MUP membuat
    baris yang status-nya diubah hilang permanen dari pipeline.
    """
    return [siapkan_arsip(entri["lama"], user, waktu) for entri in entri_ganti]


def siapkan_arsip(lama, user, waktu):
    """Tandai satu baris harga sebagai arsip. Belum disimpan ke database.

    Dipakai jalur upload maupun form edit, supaya keduanya meninggalkan jejak
    yang sama: angka lama tetap utuh, cuma tidak lagi terhitung aktif.
    """
    lama.code = _beri_akhiran(lama.code, f" #D{lama.pk}", 50)
    lama.slug = _beri_akhiran(lama.slug or slugify(lama.code), f"-d{lama.pk}", 255)
    lama.deleted = True
    lama.dat = waktu
    lama.dby = user
    return lama


BIDANG_ARSIP = ["code", "slug", "deleted", "dat", "dby"]


def simpan(hasil, distributor, user=None, ukuran_batch=500):
    """Buat harga baru dan lengkapi harga sementara yang sudah mendapat kode."""
    if not hasil.total_siap:
        return {"baru": 0, "diperbarui": 0, "diganti": 0, "ids": []}

    waktu_update = timezone.now()
    baris_arsip = _arsipkan_yang_diganti(hasil.ganti, user, waktu_update)

    # Slug yang masih terpakai dihitung SETELAH pengarsipan, supaya slug yang
    # baru saja dibebaskan bisa langsung dipakai baris penggantinya.
    entri_baru = hasil.siap + hasil.ganti
    kandidat_slug = [slugify(e["kode"]) for e in entri_baru]
    slug_terpakai = set()
    for awal in range(0, len(kandidat_slug), 1000):
        slug_terpakai.update(
            ItemPrice.objects.filter(
                slug__in=kandidat_slug[awal : awal + 1000]
            ).values_list("slug", flat=True)
        )

    baris_baru = []
    for entri in entri_baru:
        slug = slugify(entri["kode"])
        dasar, urut = slug, 1
        while slug in slug_terpakai:
            slug = f"{dasar}-{urut}"
            urut += 1
        slug_terpakai.add(slug)

        baris_baru.append(
            ItemPrice(
                code=entri["kode"],
                name=(
                    entri["kode"]
                    if entri["distitem"] is not None
                    else entri["nama_excel"][:100]
                ),
                slug=slug,
                distributor=distributor,
                distitem=entri["distitem"],
                salestype=entri["salestype"],
                effective=entri["effective"],
                hjp=entri["hjp"],
                hna=entri["hna"],
                cby=user,
            )
        )

    baris_update = []
    for entri in hasil.perbarui:
        itemprice = entri["instance"]
        itemprice.code = entri["kode"]
        itemprice.name = entri["kode"]
        itemprice.distributor = distributor
        itemprice.distitem = entri["distitem"]
        itemprice.salestype = entri["salestype"]
        itemprice.effective = entri["effective"]
        itemprice.hjp = entri["hjp"]
        itemprice.hna = entri["hna"]
        itemprice.uat = waktu_update
        itemprice.uby = user
        baris_update.append(itemprice)

    with transaction.atomic():
        if baris_arsip:
            ItemPrice.objects.bulk_update(
                baris_arsip, BIDANG_ARSIP, batch_size=ukuran_batch
            )
        ItemPrice.objects.bulk_create(baris_baru, batch_size=ukuran_batch)
        if baris_update:
            ItemPrice.objects.bulk_update(
                baris_update,
                [
                    "code",
                    "name",
                    "distributor",
                    "distitem",
                    "salestype",
                    "effective",
                    "hjp",
                    "hna",
                    "uat",
                    "uby",
                ],
                batch_size=ukuran_batch,
            )

    ids = [obj.pk for obj in baris_baru + baris_update if obj.pk is not None]
    if len(ids) < len(baris_baru) + len(baris_update):
        semua_kode = [obj.code for obj in baris_baru + baris_update]
        ids = list(
            ItemPrice.objects.filter(code__in=semua_kode).values_list("id", flat=True)
        )

    return {
        "baru": len(hasil.siap),
        "diperbarui": len(baris_update),
        "diganti": len(baris_arsip),
        "ids": ids,
    }
