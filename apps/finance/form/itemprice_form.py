from django import forms
from django.db.models import Q

from apps.finance.models.products_models import ItemPrice
from apps.finance.services.pricelist_import_services import _bulatkan_harga
from apps.supplychain.models.distributions_models import Distributor, DistributorItem


class PriceListUploadForm(forms.Form):
    """Unggah satu file Price List distributor (.xlsx, banyak sheet)."""

    distributor = forms.ModelChoiceField(
        queryset=Distributor.objects.filter(deleted=False).order_by("name"),
        label="Distributor",
        empty_label="Select distributor",
        widget=forms.Select(attrs={"class": "form-control select2"}),
    )
    berkas = forms.FileField(
        label="Excel File",
        widget=forms.ClearableFileInput(attrs={"class": "form-control-file", "accept": ".xlsx"}),
    )

    def clean_berkas(self):
        berkas = self.cleaned_data["berkas"]
        if not berkas.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Use an .xlsx file.")
        return berkas


# Di level modul, bukan atribut class: Meta adalah class bersarang dan tidak
# bisa membaca namespace class yang membungkusnya.
BIDANG_ITEMPRICE = ("distributor", "distitem", "salestype", "effective", "hna", "hjp")


class ItemPriceForm(forms.ModelForm):
    """Input satu harga, untuk koreksi atau tambahan di luar file Price List."""

    BIDANG = BIDANG_ITEMPRICE

    class Meta:
        model = ItemPrice
        fields = list(BIDANG_ITEMPRICE)
        widgets = {
            "distributor": forms.Select(attrs={"class": "form-control select2"}),
            "distitem": forms.Select(attrs={"class": "form-control select2"}),
            "salestype": forms.Select(attrs={"class": "form-control select2"}),
            "effective": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"
            ),
            "hna": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "hjp": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
        }
        labels = {
            "distitem": "Item",
            "effective": "Effective date",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for nama in BIDANG_ITEMPRICE:
            self.fields[nama].required = True

        self.fields["effective"].input_formats = ["%Y-%m-%d"]
        self.fields["distributor"].queryset = Distributor.objects.filter(
            deleted=False
        ).order_by("name")

        # Tanpa filter distributor, dropdown item berisi ribuan baris dari semua
        # distributor dan praktis tidak bisa dipakai.
        item_qs = DistributorItem.objects.filter(deleted=False).select_related("product")
        distributor_id = self.data.get("distributor") or getattr(
            self.instance, "distributor_id", None
        )
        if distributor_id:
            item_qs = item_qs.filter(distributor_id=distributor_id)
        else:
            item_qs = item_qs.none()

        # Item tanpa produk disembunyikan: combine_so_* mengambil company lewat
        # product, dan report sellingout menyaring produk yang punya group, jadi
        # harganya tidak akan pernah terpakai. Pengecualiannya item yang sedang
        # dipakai baris yang diedit — kalau ikut disaring, form edit akan
        # menolak datanya sendiri dengan "invalid choice".
        punya_produk = Q(product__isnull=False)
        terpilih = getattr(self.instance, "distitem_id", None)
        if terpilih:
            punya_produk |= Q(pk=terpilih)
        item_qs = item_qs.filter(punya_produk)
        self.fields["distitem"].queryset = item_qs.order_by("code")
        self.fields["distitem"].label_from_instance = _label_item

    def clean_hna(self):
        return self._harga("hna")

    def clean_hjp(self):
        return self._harga("hjp")

    def _harga(self, nama):
        """Bulatkan seperti jalur upload, supaya kolomnya tidak diam-diam membulatkan."""
        nilai = self.cleaned_data.get(nama)
        return None if nilai is None else _bulatkan_harga(nilai)

    def clean(self):
        data = super().clean()
        distributor = data.get("distributor")
        distitem = data.get("distitem")
        salestype = data.get("salestype")
        effective = data.get("effective")

        if distributor and distitem and distitem.distributor_id != distributor.id:
            # combine_so_* mencocokkan harga lewat distitem_id + distributor_id,
            # jadi pasangan yang tidak konsisten membuat harganya tidak pernah
            # terpakai — gagal diam-diam, bukan error.
            self.add_error(
                "distitem",
                "This item belongs to a different distributor. "
                "Pick the distributor first, then the item.",
            )

        if distributor and distitem and salestype and effective:
            bentrok = ItemPrice.objects.filter(
                distributor=distributor,
                distitem=distitem,
                salestype=salestype,
                effective=effective,
                deleted=False,
            ).exclude(pk=self.instance.pk)
            if bentrok.exists():
                self.add_error(
                    None,
                    f"A price already exists for this item, {salestype}, "
                    f"effective {effective:%d %b %Y}. Edit that row instead, "
                    "or use a different effective date.",
                )

        return data


def _label_item(item):
    """Kode wajib ikut: satu produk punya banyak kode varian sector.

    Cadangan "(no product)" praktis hanya muncul untuk item yang sedang dipakai
    baris lama saat diedit; pilihan baru selalu punya produk.
    """
    nama = item.product.name if item.product else "(no product)"
    return f"{item.code} — {nama}"
