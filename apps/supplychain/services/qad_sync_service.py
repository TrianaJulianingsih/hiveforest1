from django.db import DatabaseError, transaction
from django.db.models import Max, Q
from django.utils import timezone

from apps.supplychain.models import (
    DeliveryOrder,
    Invoice,
    InvoiceItem,
    ManufacturingItem,
    SalesOrder,
    SalesOrderItem,
    WorkOrder,
    WorkOrderComponent,
)

ID_MONTHS = (
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)

QAD_DATASETS = {
    "manufacturing_item": {
        "label": "Manufacturing Items",
        "model": ManufacturingItem,
        "base_filter": Q(deleted=False),
        "ref_field": "code",
        "part_field": "name",
    },
    "delivery_order": {
        "label": "Delivery Orders",
        "model": DeliveryOrder,
        "ref_field": "tr_nbr",
        "part_field": "tr_part",
    },
    "invoice": {
        "label": "Invoices",
        "model": Invoice,
        "ref_field": "ih_inv_nbr",
        "part_field": None,
    },
    "invoice_item": {
        "label": "Invoice Items",
        "model": InvoiceItem,
        "ref_field": "idh_inv_nbr",
        "part_field": "idh_part",
    },
    "sales_order": {
        "label": "Sales Orders",
        "model": SalesOrder,
        "ref_field": "so_nbr",
        "part_field": None,
    },
    "sales_order_item": {
        "label": "Sales Order Items",
        "model": SalesOrderItem,
        "ref_field": "sod_nbr",
        "part_field": "sod_part",
    },
    "work_order": {
        "label": "Work Orders",
        "model": WorkOrder,
        "ref_field": "wo_nbr",
        "part_field": "wo_part",
    },
    "work_order_component": {
        "label": "Work Order Components",
        "model": WorkOrderComponent,
        "ref_field": "wod_nbr",
        "part_field": "wod_part",
    },
}

QAD_DATASET_CHOICES = [("", "All Datasets")] + [
    (key, config["label"]) for key, config in QAD_DATASETS.items()
]


def to_local(value):
    if not value:
        return None
    if timezone.is_aware(value):
        return timezone.localtime(value)
    return value


def format_qad_date(value):
    local = to_local(value)
    if not local:
        return ""
    return (
        f"{local.day} {ID_MONTHS[local.month]} {local.year}, "
        f"{local.strftime('%H:%M')} WIB"
    )


def _error_message(error):
    message = str(error).strip()
    return message.splitlines()[0] if message else "Table not available."


class QadSyncMonitorService:
    """
    Last-sync summary per QAD dataset. The latest sync moment is the newest of
    Max(qad_cat) and Max(qad_uat); rows created on that date count as New, rows
    only updated on that date count as Updated.
    """

    def __init__(self, key, source_file=""):
        if key not in QAD_DATASETS:
            raise KeyError(f"Unknown QAD dataset: {key}")
        self.key = key
        self.config = QAD_DATASETS[key]
        self.source_file = (source_file or "").strip()

    @property
    def has_source_file(self):
        return self.config.get("has_source_file", True)

    def base_qs(self):
        qs = self.config["model"].objects.all()
        if self.config.get("base_filter") is not None:
            qs = qs.filter(self.config["base_filter"])
        if self.source_file and self.has_source_file:
            qs = qs.filter(source_file__icontains=self.source_file)
        return qs

    def last_at(self):
        agg = self.base_qs().aggregate(
            last_created=Max("qad_cat"),
            last_updated=Max("qad_uat"),
        )
        stamps = [d for d in (agg["last_created"], agg["last_updated"]) if d is not None]
        return max(stamps) if stamps else None

    def new_qs(self, sync_date):
        return self.base_qs().filter(qad_cat__date=sync_date)

    def updated_qs(self, sync_date):
        return (
            self.base_qs()
            .filter(qad_uat__date=sync_date)
            .exclude(qad_cat__date=sync_date)
        )

    def last_source_file(self, sync_date):
        if not self.has_source_file or not sync_date:
            return None
        return (
            self.base_qs()
            .filter(Q(qad_cat__date=sync_date) | Q(qad_uat__date=sync_date))
            .exclude(source_file__isnull=True)
            .exclude(source_file="")
            .order_by("-qad_uat")
            .values_list("source_file", flat=True)
            .first()
        )

    def summary(self, sync_date=None):
        """
        sync_date=None uses the dataset's own latest sync date.
        """
        result = {
            "key": self.key,
            "label": self.config["label"],
            "error": None,
            "total": 0,
            "last_at": None,
            "last_date": None,
            "last_date_display": "",
            "sync_date": None,
            "new_count": 0,
            "updated_count": 0,
            "last_source_file": None,
        }
        try:
            with transaction.atomic():
                last_at = self.last_at()
                last_local = to_local(last_at)
                target_date = sync_date or (last_local.date() if last_local else None)
                result.update(
                    {
                        "total": self.base_qs().count(),
                        "last_at": last_at,
                        "last_date": last_local.date() if last_local else None,
                        "last_date_display": format_qad_date(last_at),
                        "sync_date": target_date,
                    }
                )
                if target_date:
                    result.update(
                        {
                            "new_count": self.new_qs(target_date).count(),
                            "updated_count": self.updated_qs(target_date).count(),
                            "last_source_file": self.last_source_file(target_date),
                        }
                    )
        except DatabaseError as error:
            result["error"] = _error_message(error)
        return result

    def change_items(self, sync_date, limit=None):
        """
        New rows first, then Updated rows, for the given sync date.
        """
        if not sync_date:
            return []
        ref_field = self.config["ref_field"]
        part_field = self.config["part_field"]
        fields = ["pk", "qad_cat", "qad_uat", "destination", ref_field]
        if part_field:
            fields.append(part_field)
        if self.has_source_file:
            fields.append("source_file")

        items = []
        with transaction.atomic():
            for status, qs in (
                ("New", self.new_qs(sync_date)),
                ("Updated", self.updated_qs(sync_date)),
            ):
                remaining = None if limit is None else limit - len(items)
                if remaining is not None and remaining <= 0:
                    break
                rows = qs.order_by("-qad_uat", "-pk").values(*fields)
                if remaining is not None:
                    rows = rows[:remaining]
                for row in rows:
                    items.append(
                        {
                            "pk": row["pk"],
                            "reference": row[ref_field] or "",
                            "part": (row[part_field] or "") if part_field else "",
                            "destination": row["destination"] or "",
                            "source_file": row.get("source_file") or "",
                            "qad_cat": row["qad_cat"],
                            "qad_uat": row["qad_uat"],
                            "status": status,
                        }
                    )
        return items


def build_monitor(dataset="", sync_date=None, source_file=""):
    keys = [dataset] if dataset else list(QAD_DATASETS)
    summaries = [
        QadSyncMonitorService(key, source_file).summary(sync_date) for key in keys
    ]
    stamps = [s["last_at"] for s in summaries if s["last_at"]]
    overall_last_at = max(stamps) if stamps else None
    return {
        "summaries": summaries,
        "total_new": sum(s["new_count"] for s in summaries),
        "total_updated": sum(s["updated_count"] for s in summaries),
        "overall_last_at": overall_last_at,
        "overall_last_display": format_qad_date(overall_last_at),
    }
