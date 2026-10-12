import csv
import json
import uuid
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponseRedirect, JsonResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.html import format_html
from django.views.generic import CreateView, ListView, UpdateView, View

from apps.finance.models.products_models import ItemPrice
from apps.finance.form.itemprice_form import ItemPriceForm, PriceListUploadForm
from apps.finance.services import pricelist_import_services as pricelist_import
from apps.supplychain.models.distributions_models import Distributor, DistributorItem

SESSION_KEY = "itemprice_pricelist_unggahan"
SESSION_RESULT_KEY = "itemprice_pricelist_hasil"
FOLDER_UNGGAHAN = "pricelist_upload"

# Halaman hasil upload hanya menampilkan sebagian baris; sisanya dilihat lewat
# daftar harga yang sudah dipaginasi server-side.
BATAS_PRATINJAU_HASIL = 300


# Urutan kolom di tabel -> field untuk ORDER BY. Indeksnya harus sama persis
# dengan urutan <th> di template dan dengan KOLOM_TABEL di bawah.
URUTAN_KOLOM = {
    0: "effective",
    1: "distributor__name",
    2: "distitem__code",
    3: "distitem__product__name",
    4: "salestype__name",
    5: "hna",
    6: "hjp",
}

KOLOM_TABEL = [
    {"data": "effective"},
    {"data": "distributor"},
    {"data": "item_code"},
    {"data": "product"},
    {"data": "salestype"},
    {"data": "hna", "className": "text-right"},
    {"data": "hjp", "className": "text-right"},
    {"data": "action", "orderable": False, "searchable": False},
]


def _harga_dasar():
    return ItemPrice.objects.filter(deleted=False).select_related(
        "distributor", "distitem", "distitem__product", "salestype"
    )


def _cari_harga(qs, kata):
    """Filter pencarian yang dipakai tabel maupun export.

    Satu tempat supaya keduanya tidak pernah berbeda — export yang menyaring
    lain dari yang dilihat user adalah jenis kesalahan yang sulit disadari.
    """
    kata = (kata or "").strip()
    if not kata:
        return qs
    return qs.filter(
        Q(distitem__code__icontains=kata)
        | Q(distitem__product__name__icontains=kata)
        | Q(salestype__name__icontains=kata)
        | Q(distributor__name__icontains=kata)
        | Q(distributor__initial__icontains=kata)
    )


class ItemPriceListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    """Kerangka halaman saja; isinya diambil per halaman lewat ItemPriceDataView.

    Sengaja mengembalikan queryset kosong. Tabel ini bisa berisi puluhan ribu
    baris, dan merender semuanya jadi HTML membuat satu request menarik seluruh
    tabel — persis yang harus dihindari.
    """

    model = ItemPrice
    template_name = "finance/itemprice/list.html"
    context_object_name = "prices"
    permission_required = "finance.view_itemprice"

    def get_queryset(self):
        return ItemPrice.objects.none()

    def get_context_data(self, **kwargs):
        konteks = super().get_context_data(**kwargs)
        konteks.update(
            {
                "table_id": "itemprice_table",
                "ajax_url": reverse("finance:itemprice_data"),
                "columns_json": json.dumps(KOLOM_TABEL),
            }
        )
        return konteks


class ItemPriceDataView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Sumber data DataTables: satu halaman per request, bukan seluruh tabel."""

    permission_required = "finance.view_itemprice"

    def get(self, request, *args, **kwargs):
        draw = int(request.GET.get("draw", 1))
        start = int(request.GET.get("start", 0))
        panjang = int(request.GET.get("length", 25))
        cari = (request.GET.get("search[value]") or "").strip()

        dasar = ItemPrice.objects.filter(deleted=False)
        qs = _cari_harga(_harga_dasar(), cari)
        qs = qs.order_by(*self._urutan(request))

        total = dasar.count()
        total_tersaring = qs.count() if cari else total

        boleh_ubah = request.user.has_perm("finance.change_itemprice")
        baris = [self._baris(p, boleh_ubah) for p in qs[start : start + panjang]]

        return JsonResponse(
            {
                "draw": draw,
                "recordsTotal": total,
                "recordsFiltered": total_tersaring,
                "data": baris,
            }
        )

    @staticmethod
    def _urutan(request):
        indeks = request.GET.get("order[0][column]")
        arah = request.GET.get("order[0][dir]", "desc")
        field = URUTAN_KOLOM.get(int(indeks)) if indeks is not None else None
        if field is None:
            return ["-effective", "distitem__code"]
        # id ikut supaya urutan stabil antar halaman kalau nilainya kembar.
        awalan = "" if arah == "asc" else "-"
        return [f"{awalan}{field}", "-id"]

    @staticmethod
    def _angka(nilai):
        return f"{nilai:,.2f}" if nilai is not None else "-"

    @staticmethod
    def _baris(harga, boleh_ubah):
        item = harga.distitem
        produk = item.product if item else None
        aksi = ""
        if boleh_ubah:
            aksi = format_html(
                '<a href="{}" class="btn btn-sm btn-warning text-dark">'
                '<i class="fa fa-edit"></i> Edit</a>',
                reverse("finance:itemprice_edit", args=[harga.pk]),
            )

        return {
            "effective": harga.effective.strftime("%d %b %Y") if harga.effective else "-",
            "distributor": str(harga.distributor.initial or harga.distributor)
            if harga.distributor
            else "-",
            "item_code": (item.code if item else "") or "Pending code",
            "product": (produk.name if produk else "") or harga.name or "-",
            "salestype": str(harga.salestype) if harga.salestype else "-",
            "hna": ItemPriceDataView._angka(harga.hna),
            "hjp": ItemPriceDataView._angka(harga.hjp),
            "action": aksi,
        }


def _pasang_identitas(harga):
    """Isi code dan name sebelum simpan.

    ItemPrice.save() hanya membuat code kalau masih kosong, dan clean() menyusun
    slug dari name. Kalau name dibiarkan kosong, slug-nya ikut kosong dan baris
    kedua langsung bentrok. Rumus code-nya disamakan dengan jalur upload supaya
    kedua jalur menghasilkan kode yang identik untuk data yang sama.
    """
    harga.code = pricelist_import._kode_itemprice(
        harga.distributor, harga.salestype, harga.distitem, harga.effective
    )
    harga.name = harga.code
    return harga


class ItemPriceFormMixin(LoginRequiredMixin, PermissionRequiredMixin):
    model = ItemPrice
    form_class = ItemPriceForm
    template_name = "finance/itemprice/form.html"
    success_url = reverse_lazy("finance:itemprice_list")


class ItemPriceCreateView(ItemPriceFormMixin, CreateView):
    permission_required = "finance.add_itemprice"

    def get_initial(self):
        # "Save & add another" mengembalikan tiga isian yang sama untuk baris
        # berikutnya, supaya tidak diketik ulang tiap kali.
        awal = super().get_initial()
        for nama in ("distributor", "salestype", "effective"):
            nilai = self.request.GET.get(nama)
            if nilai:
                awal[nama] = nilai
        return awal

    def form_valid(self, form):
        harga = _pasang_identitas(form.save(commit=False))
        harga.cby = self.request.user
        try:
            harga.save()
        except ValidationError as exc:
            # Biasanya karena code bentrok dengan baris lama yang sudah
            # di-soft-delete. Tampilkan sebagai pesan form, bukan error 500.
            form.add_error(None, exc)
            return self.form_invalid(form)

        self.object = harga
        messages.success(self.request, "Price saved.")
        return HttpResponseRedirect(self.get_success_url())

    def get_success_url(self):
        if "simpan_lanjut" not in self.request.POST:
            return str(self.success_url)

        parameter = urlencode(
            {
                "distributor": self.object.distributor_id or "",
                "salestype": self.object.salestype_id or "",
                "effective": (
                    self.object.effective.strftime("%Y-%m-%d")
                    if self.object.effective
                    else ""
                ),
            }
        )
        return f"{reverse('finance:itemprice_add')}?{parameter}"


class ItemPriceUpdateView(ItemPriceFormMixin, UpdateView):
    """Ubah harga dengan mengarsipkan baris lama, bukan menimpanya.

    ItemPrice itu tabel historis: angka yang pernah dipakai `combine_so_*` harus
    tetap bisa ditelusuri. Menimpa di tempat akan mengubah hjpvalue bulan yang
    sudah tutup tanpa meninggalkan jejak, dan membuat jalur form berperilaku
    beda dari jalur upload yang sudah mengarsipkan.
    """

    permission_required = "finance.change_itemprice"

    def get_queryset(self):
        return ItemPrice.objects.filter(deleted=False)

    def form_valid(self, form):
        lama = self.get_object()
        data = form.cleaned_data

        if not any(getattr(lama, nama) != data[nama] for nama in ItemPriceForm.BIDANG):
            messages.info(self.request, "Nothing changed.")
            return HttpResponseRedirect(str(self.success_url))

        baru = _pasang_identitas(
            ItemPrice(**{nama: data[nama] for nama in ItemPriceForm.BIDANG})
        )
        baru.cby = self.request.user

        try:
            with transaction.atomic():
                pricelist_import.siapkan_arsip(lama, self.request.user, timezone.now())
                lama.save(update_fields=pricelist_import.BIDANG_ARSIP)
                baru.save()
        except ValidationError as exc:
            form.add_error(None, exc)
            return self.form_invalid(form)

        self.object = baru
        messages.success(
            self.request, "Price updated. The previous row was kept as an archive."
        )
        return HttpResponseRedirect(str(self.success_url))


class _Penyangga:
    """Penulis palsu untuk csv.writer: mengembalikan barisnya, tidak menyimpan.

    Ini yang membuat export bisa di-stream — tidak ada satu pun titik di mana
    seluruh isi file berada di memori sekaligus.
    """

    def write(self, nilai):
        return nilai


class ItemPriceExportView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Export seluruh harga ke CSV, mengikuti pencarian yang sedang aktif.

    Dibuat terpisah dari tombol export bawaan DataTables: dengan serverSide,
    tombol itu hanya mengekspor baris yang sedang tampil di layar, sehingga
    orang mengira dapat semua data padahal cuma satu halaman.
    """

    permission_required = "finance.view_itemprice"

    JUDUL = [
        "Effective",
        "Distributor",
        "Item Code",
        "Product",
        "Sales Type",
        "HNA",
        "HJP",
        "Price Code",
    ]

    def get(self, request, *args, **kwargs):
        cari = request.GET.get("search", "")
        qs = _cari_harga(_harga_dasar(), cari).order_by(
            "-effective", "distitem__code", "-id"
        )

        stempel = timezone.localtime().strftime("%Y%m%d-%H%M")
        nama_berkas = f"itemprice-{stempel}.csv"

        tanggapan = StreamingHttpResponse(
            self._baris_csv(qs), content_type="text/csv; charset=utf-8"
        )
        tanggapan["Content-Disposition"] = f'attachment; filename="{nama_berkas}"'
        return tanggapan

    def _baris_csv(self, qs):
        penulis = csv.writer(_Penyangga())

        # BOM supaya Excel membaca file ini sebagai UTF-8; tanpa itu nama produk
        # beraksen tampil rusak saat dibuka lewat double-click di Windows.
        yield "﻿"
        yield penulis.writerow(self.JUDUL)

        # iterator() menahan Django agar tidak menyimpan seluruh hasil query di
        # cache queryset — inti dari kenapa export ini aman untuk tabel besar.
        for harga in qs.iterator(chunk_size=2000):
            item = harga.distitem
            produk = item.product if item else None
            yield penulis.writerow(
                [
                    harga.effective.strftime("%Y-%m-%d") if harga.effective else "",
                    (harga.distributor.initial or harga.distributor.name)
                    if harga.distributor
                    else "",
                    item.code if item else "",
                    produk.name if produk else "",
                    harga.salestype.name if harga.salestype else "",
                    # Angka ditulis polos tanpa pemisah ribuan supaya Excel
                    # mengenalinya sebagai bilangan, bukan teks.
                    "" if harga.hna is None else str(harga.hna),
                    "" if harga.hjp is None else str(harga.hjp),
                    harga.code or "",
                ]
            )


class ItemPriceItemOptions(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Isi dropdown Item mengikuti Distributor yang sedang dipilih."""

    permission_required = "finance.view_itemprice"

    def get(self, request, *args, **kwargs):
        distributor_id = request.GET.get("distributor")
        if not distributor_id:
            return JsonResponse({"items": []})

        # Item tanpa produk sengaja tidak ditawarkan — harganya tidak akan
        # pernah terpakai combine_so_* maupun report sellingout.
        items = (
            DistributorItem.objects.filter(
                deleted=False,
                distributor_id=distributor_id,
                product__isnull=False,
            )
            .select_related("product")
            .order_by("code")
        )

        return JsonResponse(
            {
                "items": [
                    {"id": item.id, "label": f"{item.code} — {item.product.name}"}
                    for item in items
                ]
            }
        )


class ItemPriceLastPrice(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Harga terakhir item, sebagai pembanding saat mengetik.

    Bukan hiasan: kalau item yang dipilih keliru, angka lama yang muncul akan
    terasa janggal. Pengaman yang bekerja tanpa validasi rumit.
    """

    permission_required = "finance.view_itemprice"

    def get(self, request, *args, **kwargs):
        distitem_id = request.GET.get("distitem")
        if not distitem_id:
            return JsonResponse({"ada": False})

        qs = ItemPrice.objects.filter(distitem_id=distitem_id, deleted=False)
        salestype_id = request.GET.get("salestype")
        if salestype_id:
            qs = qs.filter(salestype_id=salestype_id)

        terakhir = qs.select_related("salestype").order_by("-effective", "-id").first()
        if terakhir is None:
            return JsonResponse({"ada": False})

        return JsonResponse(
            {
                "ada": True,
                "hna": str(terakhir.hna or ""),
                "hjp": str(terakhir.hjp or ""),
                "effective": (
                    terakhir.effective.strftime("%d %b %Y") if terakhir.effective else ""
                ),
                "salestype": str(terakhir.salestype or ""),
            }
        )


class ItemPriceUploadView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Langkah 1: unggah file, lalu tampilkan pratinjau hasil pembacaan.

    File disimpan sementara dan dibaca ulang saat dikonfirmasi, bukan disimpan
    di session. Isi satu file bisa ribuan baris, dan membaca ulang dari berkas
    yang sama menjamin yang tersimpan persis sama dengan yang dipratinjau.
    """

    template_name = "finance/itemprice/upload.html"
    permission_required = "finance.add_itemprice"

    def get(self, request, *args, **kwargs):
        self._bersihkan_sisa(request)
        request.session.pop(SESSION_RESULT_KEY, None)
        return render(request, self.template_name, {"form": PriceListUploadForm()})

    def post(self, request, *args, **kwargs):
        form = PriceListUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(request, self.template_name, {"form": form})

        self._bersihkan_sisa(request)

        distributor = form.cleaned_data["distributor"]
        berkas = form.cleaned_data["berkas"]
        path = default_storage.save(
            f"{FOLDER_UNGGAHAN}/{uuid.uuid4().hex}.xlsx", berkas
        )
        request.session[SESSION_KEY] = {
            "path": path,
            "distributor": distributor.pk,
            "nama_berkas": berkas.name,
        }

        with default_storage.open(path, "rb") as f:
            hasil = pricelist_import.baca_pricelist(f, distributor)

        return render(
            request,
            self.template_name,
            {
                "form": form,
                "hasil": hasil,
                "distributor": distributor,
                "nama_berkas": berkas.name,
            },
        )

    @staticmethod
    def _bersihkan_sisa(request):
        sisa = request.session.pop(SESSION_KEY, None)
        if sisa and default_storage.exists(sisa["path"]):
            default_storage.delete(sisa["path"])


class ItemPriceUploadConfirmView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Langkah 2: simpan baris yang lolos pratinjau."""

    permission_required = "finance.add_itemprice"

    def post(self, request, *args, **kwargs):
        unggahan = request.session.get(SESSION_KEY)
        if not unggahan or not default_storage.exists(unggahan["path"]):
            messages.error(
                request,
                "The uploaded file is no longer available. Please upload it again.",
            )
            return redirect("finance:itemprice_upload")

        distributor = Distributor.objects.filter(pk=unggahan["distributor"]).first()
        if distributor is None:
            messages.error(request, "Distributor not found. Please upload the file again.")
            return redirect("finance:itemprice_upload")

        with default_storage.open(unggahan["path"], "rb") as f:
            hasil = pricelist_import.baca_pricelist(f, distributor)

        hasil_simpan = pricelist_import.simpan(
            hasil, distributor, user=request.user
        )

        default_storage.delete(unggahan["path"])
        request.session.pop(SESSION_KEY, None)
        # Hanya sebagian id yang dibawa ke halaman hasil. Satu file bisa
        # menghasilkan ribuan baris, dan menyimpan semuanya di session membuat
        # cookie/row session membengkak sekaligus memaksa halaman hasil merender
        # ribuan baris sekaligus. Angka ringkasannya tetap yang sebenarnya.
        semua_id = hasil_simpan["ids"]
        request.session[SESSION_RESULT_KEY] = {
            "id_disimpan": semua_id[:BATAS_PRATINJAU_HASIL],
            "id_tersimpan_total": len(semua_id),
            "total_baru": hasil_simpan["baru"],
            "total_diperbarui": hasil_simpan["diperbarui"],
            "total_diganti": hasil_simpan["diganti"],
            "total_disimpan": (
                hasil_simpan["baru"]
                + hasil_simpan["diperbarui"]
                + hasil_simpan["diganti"]
            ),
            "total_sudah_sama": hasil.total_sudah_sama,
            "total_dilewati": hasil.total_masalah,
            "distributor": str(distributor),
            "nama_berkas": unggahan["nama_berkas"],
        }
        return redirect("finance:itemprice_upload_result")


class ItemPriceUploadResultView(LoginRequiredMixin, PermissionRequiredMixin, View):
    """Tampilkan ItemPrice yang dibuat atau diperbarui oleh unggahan terakhir."""

    template_name = "finance/itemprice/upload_result.html"
    permission_required = "finance.add_itemprice"

    def get(self, request, *args, **kwargs):
        hasil = request.session.get(SESSION_RESULT_KEY)
        if hasil is None:
            return redirect("finance:itemprice_upload")

        prices = (
            ItemPrice.objects.filter(id__in=hasil["id_disimpan"], deleted=False)
            .select_related("distributor", "distitem", "distitem__product", "salestype")
            .order_by("-effective", "distitem__code")
        )
        ditampilkan = len(hasil.get("id_disimpan") or [])
        return render(
            request,
            self.template_name,
            {
                "hasil": hasil,
                "prices": prices,
                "ditampilkan": ditampilkan,
                "ada_sisa": hasil.get("id_tersimpan_total", ditampilkan) > ditampilkan,
            },
        )
