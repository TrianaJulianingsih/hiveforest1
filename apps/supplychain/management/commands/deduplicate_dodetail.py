import logging
from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Count
from apps.supplychain.models import DODetail

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Deduplicate DODetail records that share the same transaction_number."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate deduplication without deleting any records from database.",
        )
        parser.add_argument(
            "--batch-size",
            type=int,
            default=1000,
            help="Batch size for delete operations (default: 1000).",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        batch_size = options["batch_size"]

        self.stdout.write(self.style.NOTICE("🔍 Scanning for duplicate transaction numbers in supplychain_dodetail..."))

        duplicate_groups = (
            DODetail.objects.exclude(transaction_number__isnull=True)
            .exclude(transaction_number="")
            .values("transaction_number")
            .annotate(cnt=Count("id"))
            .filter(cnt__gt=1)
        )

        total_groups = duplicate_groups.count()
        if total_groups == 0:
            self.stdout.write(self.style.SUCCESS("✅ No duplicate records found in supplychain_dodetail!"))
            return

        self.stdout.write(
            self.style.WARNING(f"Found {total_groups} duplicate groups sharing the same transaction_number.")
        )

        duplicate_tns = [d["transaction_number"] for d in duplicate_groups]

        # Fetch all duplicate records ordered by transaction_number, -id (latest first)
        all_dup_records = (
            DODetail.objects.filter(transaction_number__in=duplicate_tns)
            .values("id", "transaction_number", "code", "cat")
            .order_by("transaction_number", "-id")
        )

        records_by_tn = {}
        for rec in all_dup_records:
            tn = rec["transaction_number"]
            if tn not in records_by_tn:
                records_by_tn[tn] = []
            records_by_tn[tn].append(rec)

        ids_to_delete = []
        for tn, recs in records_by_tn.items():
            # Keep the newest record (first element since sorted by -id), mark older ones for deletion
            keep_rec = recs[0]
            delete_recs = recs[1:]
            for r in delete_recs:
                ids_to_delete.append(r["id"])

        self.stdout.write(
            self.style.WARNING(
                f"Total duplicate rows to delete: {len(ids_to_delete)} (Keeping 1 unique row per transaction_number)"
            )
        )

        if dry_run:
            self.stdout.write(
                self.style.SUCCESS(
                    f"🚀 [DRY-RUN] Would delete {len(ids_to_delete)} records. No changes made to database."
                )
            )
            return

        # Execute deletion in chunks
        self.stdout.write(self.style.NOTICE("🗑️ Deleting duplicate records..."))
        total_deleted = 0
        with transaction.atomic():
            for i in range(0, len(ids_to_delete), batch_size):
                chunk = ids_to_delete[i : i + batch_size]
                deleted_count, _ = DODetail.objects.filter(id__in=chunk).delete()
                total_deleted += deleted_count

        self.stdout.write(
            self.style.SUCCESS(
                f"🎉 Successfully deleted {total_deleted} duplicate DODetail records! Database is now clean."
            )
        )
