"""
purchase_order_import_service.py
Service to handle Excel (.xlsx, .xls) and CSV (.csv) parsing, template generation,
and importing for POExportHeader and POExportDetail matching the enterprise format.
"""

import io
import re
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from django.db import transaction
from django.utils import timezone

from apps.supplychain.models import (
    POExportHeader,
    POExportDetail,
    DistributorItem,
    Customer,
    Incoterms,
)
from apps.base.models.location_models import Country
from apps.base.models.currency_models import Currency


MONTH_MAPPING = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


class PurchaseOrderImportService:
    TEMPLATE_HEADERS = [
        ("po_id", "PO ID / Code", "2026-001-TL"),
        ("country", "Country Name", "THAILAND"),
        ("country_code", "Country Code", "TL"),
        ("company_name", "Company / Customer", "Thai Otsuka Pharmaceutical Co. Ltd."),
        ("po_no", "PO Number", "4520004985"),
        ("purchase_date", "Purchase Date", "1-Oct-25"),
        ("coo_no", "COO No", "001"),
        ("coo_date", "COO Date", "10-Oct-25"),
        ("product_item", "Product Item", "BFluid 1000 ml"),
        ("qty", "Quantity", "26,880"),
        ("unit_price", "Unit Price", "5.70"),
        ("total", "Total Amount", "153,216.00"),
        ("currency", "Currency", "USD"),
        ("incoterms", "Incoterms", "CIF"),
        ("eta_requested", "ETA Requested", "Jan '26"),
        ("remarks", "Remarks / Notes", "First order batch"),
    ]

    SAMPLE_ROWS = [
        [
            "2026-001-TL", "THAILAND", "TL", "Thai Otsuka Pharmaceutical Co. Ltd.",
            "4520004985", "1-Oct-25", "001", "10-Oct-25",
            "BFluid 1000 ml", "26880", "5.70", "153216.00",
            "USD", "CIF", "Jan '26", "Batch order pertama"
        ],
        [
            "2026-001-TL", "THAILAND", "TL", "Thai Otsuka Pharmaceutical Co. Ltd.",
            "4520004985", "1-Oct-25", "001", "10-Oct-25",
            "Aminoleban Oral 50g", "12000", "2.85", "34200.00",
            "USD", "CIF", "Jan '26", "Item kedua pada PO yang sama"
        ],
        [
            "2026-002-VN", "VIETNAM", "VN", "Vietnam Otsuka Pharmaceutical Co. Ltd.",
            "4520004986", "15-Oct-25", "002", "20-Oct-25",
            "Otsu-D5 500 ml", "15000", "1.25", "18750.00",
            "USD", "FOB", "Feb '26", "Regular shipment"
        ],
    ]

    @classmethod
    def generate_excel_template(cls) -> io.BytesIO:
        wb = Workbook()
        ws = wb.active
        ws.title = "Purchase Orders"

        # Headers styling
        header_fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
        header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        thin_border = Border(
            left=Side(style="thin", color="CCCCCC"),
            right=Side(style="thin", color="CCCCCC"),
            top=Side(style="thin", color="CCCCCC"),
            bottom=Side(style="thin", color="CCCCCC")
        )

        headers = [h[0] for h in cls.TEMPLATE_HEADERS]
        ws.append(headers)

        # Style header row
        for col_num, _ in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_num)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        # Add sample data rows (demonstrating 1 PO Header with multiple Detail items)
        for row_idx, sample_row in enumerate(cls.SAMPLE_ROWS, start=2):
            ws.append(sample_row)
            for col_num in range(1, len(sample_row) + 1):
                cell = ws.cell(row=row_idx, column=col_num)
                cell.alignment = Alignment(horizontal="left", vertical="center")
                cell.border = thin_border

        # Auto-adjust column widths
        for col in ws.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = get_column_letter(col[0].column)
            ws.column_dimensions[col_letter].width = max(max_len + 4, 16)

        # Sheet 2: Petunjuk Pengisian / Instructions
        ws_info = wb.create_sheet(title="Petunjuk Pengisian")
        info_header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        info_headers = ["Nama Kolom", "Tipe Data / Bagian", "Wajib?", "Keterangan / Contoh"]
        ws_info.append(info_headers)

        for col_num, _ in enumerate(info_headers, 1):
            cell = ws_info.cell(row=1, column=col_num)
            cell.fill = info_header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal="center", vertical="center")
            cell.border = thin_border

        guide_rows = [
            ("po_no", "Header (POExportHeader)", "Ya", "Nomor PO unik. Baris dengan nomor PO yang sama otomatis dikelompokkan ke 1 Header."),
            ("po_id", "Header (POExportHeader)", "Tidak", "Kode / Ref PO Eksternal (contoh: 2026-001-TL)"),
            ("country", "Header (POExportHeader)", "Tidak", "Nama Negara tujuan/asal (contoh: THAILAND, VIETNAM, INDONESIA)"),
            ("country_code", "Header (POExportHeader)", "Tidak", "Kode Negara 2 huruf (contoh: TL, VN, ID)"),
            ("company_name", "Header (POExportHeader)", "Tidak", "Nama Perusahaan Customer (otomatis dipetakan ke Master Customer supplychain_customer)"),
            ("purchase_date", "Header (POExportHeader)", "Tidak", "Tanggal PO (format: YYYY-MM-DD, 1-Oct-25, atau 01/10/2025)"),
            ("coo_no", "Header (POExportHeader)", "Tidak", "Nomor COO (Certificate of Origin)"),
            ("coo_date", "Header (POExportHeader)", "Tidak", "Tanggal COO (format: YYYY-MM-DD atau 10-Oct-25)"),
            ("currency", "Header & Detail", "Tidak", "Mata uang PO (contoh: USD, IDR, EUR, JPY). Default: USD"),
            ("incoterms", "Header (POExportHeader)", "Tidak", "Pilihan Incoterms: FOB, CIF, EXW, FCA, CPT, CIP, DAP, DPU, DDP, CFR"),
            ("eta_requested", "Header (POExportHeader)", "Tidak", "Permintaan ETA (format: Jan '26 atau YYYY-MM-DD)"),
            ("product_item", "Detail (POExportDetail)", "Ya", "Nama atau kode barang distributor yang dipesan."),
            ("qty", "Detail (POExportDetail)", "Ya", "Kuantitas pesanan (contoh: 26880)"),
            ("unit_price", "Detail (POExportDetail)", "Ya", "Harga satuan per item (contoh: 5.70)"),
            ("total", "Detail (POExportDetail)", "Tidak", "Total nilai item. Jika kosong, dihitung otomatis (Qty × Unit Price)."),
            ("remarks", "Header / Detail", "Tidak", "Catatan tambahan untuk pesanan atau baris item."),
        ]

        for r_idx, g_row in enumerate(guide_rows, start=2):
            ws_info.append(g_row)
            for c_idx in range(1, len(g_row) + 1):
                cell = ws_info.cell(row=r_idx, column=c_idx)
                cell.border = thin_border
                cell.alignment = Alignment(horizontal="left", vertical="center")

        for col in ws_info.columns:
            max_len = max(len(str(cell.value or "")) for cell in col)
            col_letter = get_column_letter(col[0].column)
            ws_info.column_dimensions[col_letter].width = max(max_len + 4, 18)

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    @classmethod
    def parse_file(cls, uploaded_file) -> pd.DataFrame:
        filename = getattr(uploaded_file, "name", "data.csv").lower()
        if filename.endswith(".xlsx") or filename.endswith(".xls"):
            df = pd.read_excel(uploaded_file, engine="openpyxl" if filename.endswith(".xlsx") else None)
        else:
            try:
                content = uploaded_file.read() if hasattr(uploaded_file, "read") else uploaded_file
                if isinstance(content, bytes):
                    content_str = content.decode("utf-8")
                else:
                    content_str = str(content)
            except UnicodeDecodeError:
                if hasattr(uploaded_file, "seek"):
                    uploaded_file.seek(0)
                content = uploaded_file.read()
                content_str = content.decode("latin-1")

            # Clean leading non-header title lines if any
            lines = content_str.splitlines()
            header_idx = 0
            for i, line in enumerate(lines[:15]):
                line_lower = line.lower()
                if "po_no" in line_lower or "po_id" in line_lower or "product_item" in line_lower:
                    header_idx = i
                    break

            cleaned_csv = "\n".join(lines[header_idx:])
            df = pd.read_csv(io.StringIO(cleaned_csv), encoding="utf-8")

        return df

    @classmethod
    def _parse_date(cls, val):
        if pd.isna(val) or val is None or str(val).strip() == "":
            return None
        if isinstance(val, (datetime, date)):
            return val if isinstance(val, date) else val.date()

        val_str = str(val).strip()

        # Handle 'Jan '26', 'March '26', 'Feb 26', 'Sept '26'
        month_year_match = re.match(r"^([A-Za-z]+)\s*'?(\d{2,4})$", val_str)
        if month_year_match:
            month_name = month_year_match.group(1).lower()
            year_num = int(month_year_match.group(2))
            if year_num < 100:
                year_num += 2000
            month_num = MONTH_MAPPING.get(month_name)
            if month_num:
                return date(year_num, month_num, 1)

        # Handle '1-Oct-25', '24-Mar-26', '10-Oct-2025'
        day_month_year_match = re.match(r"^(\d{1,2})-([A-Za-z]+)-(\d{2,4})$", val_str)
        if day_month_year_match:
            day_num = int(day_month_year_match.group(1))
            month_name = day_month_year_match.group(2).lower()
            year_num = int(day_month_year_match.group(3))
            if year_num < 100:
                year_num += 2000
            month_num = MONTH_MAPPING.get(month_name)
            if month_num:
                try:
                    return date(year_num, month_num, day_num)
                except ValueError:
                    pass

        # Standard formats
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%Y/%m/%d", "%d-%m-%Y", "%d-%b-%y", "%d-%b-%Y"):
            try:
                return datetime.strptime(val_str, fmt).date()
            except ValueError:
                continue

        try:
            return pd.to_datetime(val_str).date()
        except Exception:
            return None

    @classmethod
    def _clean_str(cls, val):
        if pd.isna(val) or val is None:
            return ""
        s = str(val).strip()
        return "" if s.lower() == "nan" else s

    @classmethod
    def _clean_decimal(cls, val):
        if pd.isna(val) or val is None:
            return None
        s = str(val).replace(",", "").replace("$", "").replace("Rp", "").replace(" ", "").strip()
        if not s or s.lower() == "nan":
            return None
        try:
            return Decimal(s)
        except (InvalidOperation, ValueError):
            return None

    @classmethod
    def process_import(cls, uploaded_file, *, dry_run=False, current_user=None):
        df = cls.parse_file(uploaded_file)
        if df.empty:
            return {
                "status": "error",
                "message": "The uploaded file contains no data rows.",
                "total_rows": 0,
                "success_count": 0,
                "error_count": 0,
                "errors": ["File is empty."],
            }

        # Normalize column names
        col_mapping = {}
        for col in df.columns:
            norm_col = str(col).strip().lower().replace("*", "").replace(" ", "_")
            if "po_id" in norm_col:
                col_mapping[col] = "po_id"
            elif "po_no" in norm_col or "pono" in norm_col or norm_col == "po":
                col_mapping[col] = "po_no"
            elif "country_code" in norm_col:
                col_mapping[col] = "country_code"
            elif "country" in norm_col or "negara" in norm_col:
                col_mapping[col] = "country"
            elif "company" in norm_col:
                col_mapping[col] = "company_name"
            elif "purchase_date" in norm_col or "tgl_po" in norm_col:
                col_mapping[col] = "purchase_date"
            elif "coo_no" in norm_col:
                col_mapping[col] = "coo_no"
            elif "coo_date" in norm_col:
                col_mapping[col] = "coo_date"
            elif "product_item" in norm_col or "product" in norm_col or "item" in norm_col or "barang" in norm_col:
                col_mapping[col] = "product_item"
            elif "qty" in norm_col or "quantity" in norm_col or "jumlah" in norm_col:
                col_mapping[col] = "qty"
            elif "unit_price" in norm_col or "price" in norm_col or "harga" in norm_col:
                col_mapping[col] = "unit_price"
            elif "total" in norm_col:
                col_mapping[col] = "total"
            elif "currency" in norm_col or "mata_uang" in norm_col:
                col_mapping[col] = "currency"
            elif "incoterm" in norm_col:
                col_mapping[col] = "incoterms"
            elif "eta" in norm_col:
                col_mapping[col] = "eta_requested"
            elif "remark" in norm_col or "catatan" in norm_col:
                col_mapping[col] = "remarks"

        df = df.rename(columns=col_mapping)

        # Country normalization & cache
        country_aliases = {
            "thailand": "Thailand",
            "tl": "Thailand",
            "hongkong": "Hong Kong",
            "hk": "Hong Kong",
            "philippines": "Philippines",
            "pp": "Philippines",
            "ph": "Philippines",
            "mongolia": "Mongolia",
            "mn": "Mongolia",
            "india": "India",
            "id": "Indonesia",
            "indonesia": "Indonesia",
            "dm": "Indonesia",
            "pakistan": "Pakistan",
            "pk": "Pakistan",
            "vietnam": "Vietnam",
            "vt": "Vietnam",
            "vn": "Vietnam",
            "myanmar": "Myanmar",
            "my": "Myanmar",
            "mm": "Myanmar",
        }

        # Cache lookups
        countries_cache = {c.name.strip().casefold(): c for c in Country.objects.all()}
        currencies_cache = {c.code.strip().casefold(): c for c in Currency.objects.all()}
        items_cache = {item.name.strip().casefold(): item for item in DistributorItem.objects.all()}
        customers_cache = {c.name.strip().casefold(): c for c in Customer.objects.all()}
        for item in DistributorItem.objects.filter(code__isnull=False):
            if item.code:
                items_cache[item.code.strip().casefold()] = item

        default_currency = Currency.objects.filter(code="USD").first() or Currency.objects.filter(is_default=True).first() or Currency.objects.first()
        valid_incoterms = {choice[0].upper(): choice[0] for choice in Incoterms.choices}

        errors = []

        # Tracking last seen parent values for forward-fill rows
        last_po_id = ""
        last_country = None
        last_company = ""
        last_customer = None
        last_po_no = ""
        last_purchase_date = None
        last_coo_no = ""
        last_coo_date = None
        last_currency = default_currency
        last_incoterms = Incoterms.CIF
        last_eta = None

        total_rows = 0
        parsed_items = []

        for idx, row in df.iterrows():
            product_val = cls._clean_str(row.get("product_item"))
            po_no_raw = cls._clean_str(row.get("po_no"))
            po_id_raw = cls._clean_str(row.get("po_id"))
            country_raw = cls._clean_str(row.get("country"))
            qty_raw = cls._clean_decimal(row.get("qty"))
            unit_price_raw = cls._clean_decimal(row.get("unit_price"))

            # Skip entirely blank rows
            if not product_val and not po_no_raw and not po_id_raw and not qty_raw:
                continue

            total_rows += 1

            # Update Forward-fill values if present on current row
            if po_id_raw:
                last_po_id = po_id_raw
            if po_no_raw:
                last_po_no = po_no_raw
            if country_raw:
                c_name_norm = country_aliases.get(country_raw.casefold(), country_raw.title())
                country_obj = countries_cache.get(c_name_norm.casefold()) or countries_cache.get(country_raw.casefold())
                if not country_obj:
                    country_obj, _ = Country.objects.get_or_create(
                        name=c_name_norm,
                        defaults={"code": country_raw[:10].upper(), "status": 1}
                    )
                    countries_cache[c_name_norm.casefold()] = country_obj
                    countries_cache[country_raw.casefold()] = country_obj
                last_country = country_obj
            elif not last_country and cls._clean_str(row.get("country_code")):
                cc_val = cls._clean_str(row.get("country_code")).casefold()
                c_name_norm = country_aliases.get(cc_val, cc_val.upper())
                country_obj = countries_cache.get(c_name_norm.casefold())
                if not country_obj:
                    country_obj, _ = Country.objects.get_or_create(
                        name=c_name_norm,
                        defaults={"code": cc_val.upper(), "status": 1}
                    )
                    countries_cache[c_name_norm.casefold()] = country_obj
                last_country = country_obj

            company_raw = cls._clean_str(row.get("company_name"))
            if company_raw:
                last_company = company_raw
                cust_obj = customers_cache.get(company_raw.casefold())
                if not cust_obj:
                    cust_obj, _ = Customer.objects.get_or_create(
                        name=company_raw,
                        defaults={
                            "code": re.sub(r"[^A-Z0-9]", "", company_raw.upper())[:20] or f"CUST-{idx:04d}",
                            "country": last_country,
                            "status": 1,
                        }
                    )
                    customers_cache[company_raw.casefold()] = cust_obj
                last_customer = cust_obj

            p_date_parsed = cls._parse_date(row.get("purchase_date"))
            if p_date_parsed:
                last_purchase_date = p_date_parsed

            coo_no_raw = cls._clean_str(row.get("coo_no"))
            if coo_no_raw:
                last_coo_no = coo_no_raw

            coo_date_parsed = cls._parse_date(row.get("coo_date"))
            if coo_date_parsed:
                last_coo_date = coo_date_parsed

            curr_raw = cls._clean_str(row.get("currency"))
            if curr_raw:
                curr_obj = currencies_cache.get(curr_raw.casefold())
                if not curr_obj:
                    curr_obj, _ = Currency.objects.get_or_create(
                        code=curr_raw.upper(),
                        defaults={"name": curr_raw.upper(), "symbol": curr_raw.upper(), "status": 1}
                    )
                    currencies_cache[curr_raw.casefold()] = curr_obj
                last_currency = curr_obj

            inco_raw = cls._clean_str(row.get("incoterms")).upper()
            if inco_raw in valid_incoterms:
                last_incoterms = valid_incoterms[inco_raw]

            eta_parsed = cls._parse_date(row.get("eta_requested"))
            if eta_parsed:
                last_eta = eta_parsed

            # If no product item specified, this is a header-only row
            if not product_val:
                continue

            po_number = po_no_raw or last_po_no
            if not po_number:
                po_number = last_po_id or f"PO-{idx:04d}"

            # Product Item lookup / auto-create
            item_obj = items_cache.get(product_val.casefold())
            if not item_obj:
                item_obj, _ = DistributorItem.objects.get_or_create(
                    name=product_val,
                    defaults={
                        "code": re.sub(r"[^A-Z0-9]", "", product_val.upper())[:20] or f"ITEM-{idx:04d}",
                        "initial": product_val[:10],
                        "status": 1
                    }
                )
                items_cache[product_val.casefold()] = item_obj

            qty = qty_raw if qty_raw is not None else Decimal("1.00")
            unit_price = unit_price_raw if unit_price_raw is not None else Decimal("0.00")
            total_val = cls._clean_decimal(row.get("total")) or (qty * unit_price)

            remarks_val = cls._clean_str(row.get("remarks"))
            combined_remarks = []
            if last_company:
                combined_remarks.append(f"Customer: {last_company}")
            if remarks_val:
                combined_remarks.append(remarks_val)
            final_remarks = " | ".join(combined_remarks)

            parsed_items.append({
                "po_no": po_number,
                "po_id": po_id_raw or last_po_id or "",
                "country": last_country,
                "customer": last_customer,
                "purchase_date": p_date_parsed or last_purchase_date or date.today(),
                "coo_no": coo_no_raw or last_coo_no or "",
                "coo_date": coo_date_parsed or last_coo_date,
                "currency": last_currency or default_currency,
                "incoterms": last_incoterms,
                "eta_requested": eta_parsed or last_eta,
                "header_remarks": final_remarks,
                "distributoritem": item_obj,
                "qty": qty,
                "unit_price": unit_price,
                "total": total_val,
                "detail_remarks": remarks_val,
            })

        # Process / Save to DB
        created_headers = 0
        updated_headers = 0
        created_details = 0
        updated_details = 0

        headers_map = {}

        if not dry_run and parsed_items:
            with transaction.atomic():
                for item_data in parsed_items:
                    po_num = item_data["po_no"]
                    if po_num not in headers_map:
                        header = POExportHeader.objects.filter(po_no=po_num).first()
                        is_new_header = False
                        if not header:
                            header = POExportHeader(po_no=po_num)
                            is_new_header = True
                            if current_user:
                                header.cby = current_user
                        if current_user:
                            header.mby = current_user

                        header.po_id = item_data["po_id"] or header.po_id or ""
                        header.country = item_data["country"] or header.country
                        if item_data.get("customer"):
                            header.customer = item_data["customer"]
                        header.purchase_date = item_data["purchase_date"] or header.purchase_date
                        header.coo_no = item_data["coo_no"] or header.coo_no or ""
                        header.coo_date = item_data["coo_date"] or header.coo_date
                        header.currency = item_data["currency"] or header.currency
                        header.incoterms = item_data["incoterms"] or header.incoterms
                        header.eta_requested = item_data["eta_requested"] or header.eta_requested
                        header.remarks = item_data["header_remarks"] or header.remarks
                        header.status = 1
                        header.save()

                        if is_new_header:
                            created_headers += 1
                        else:
                            updated_headers += 1

                        headers_map[po_num] = header
                    else:
                        header = headers_map[po_num]

                    # Find or create detail
                    detail = POExportDetail.objects.filter(
                        header=header,
                        distributoritem=item_data["distributoritem"]
                    ).first()

                    is_new_detail = False
                    if not detail:
                        detail = POExportDetail(
                            header=header,
                            distributoritem=item_data["distributoritem"]
                        )
                        is_new_detail = True
                        if current_user:
                            detail.cby = current_user
                    if current_user:
                        detail.mby = current_user

                    detail.item_description = item_data["distributoritem"].name
                    detail.qty = item_data["qty"]
                    detail.unit_price = item_data["unit_price"]
                    detail.total = item_data["total"]
                    detail.currency = item_data["currency"]
                    detail.remarks = item_data["detail_remarks"]
                    detail.status = 1
                    detail.save()

                    if is_new_detail:
                        created_details += 1
                    else:
                        updated_details += 1
        else:
            # Dry run simulation
            unique_pos = {i["po_no"] for i in parsed_items}
            created_headers = len(unique_pos)
            created_details = len(parsed_items)

        return {
            "status": "success" if parsed_items else "error",
            "dry_run": dry_run,
            "total_rows": total_rows,
            "success_count": len(parsed_items),
            "created_count": created_details,
            "updated_count": updated_details,
            "headers_count": created_headers + updated_headers,
            "error_count": len(errors),
            "errors": errors[:25],
            "message": (
                f"Validation OK: {len(parsed_items)} baris data ({len({i['po_no'] for i in parsed_items})} PO Header) siap diimpor."
                if dry_run
                else f"Import Berhasil: {created_details + updated_details} detail item untuk {created_headers + updated_headers} PO Header berhasil diproses."
            ),
        }
