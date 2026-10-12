import json
import os
import re
import sys
from datetime import datetime
from difflib import SequenceMatcher
from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.text import slugify

from apps.base.models.people_models import Person, Gender
from apps.humancapital.models.employee_models import Employee


def clean_text(t):
    """Clean text by removing punctuation, uppercasing, and normalizing whitespace."""
    if not t:
        return ""
    t = re.sub(r"[^\w\s]", " ", str(t).upper())
    return " ".join(t.split())


def is_name_match(name1, name2):
    """
    Check if two names refer to the same person.
    Handles:
    - Exact match
    - Substring / prefix match (abbreviated middle/last names)
    - High string similarity (>= 0.75)
    - Word set overlap (e.g. 'M HARIS PURNOMO' vs 'MOCHAMAD HARIS PURNOMO')
    """
    n1 = clean_text(name1)
    n2 = clean_text(name2)
    if not n1 or not n2:
        return False
    if n1 == n2:
        return True
    if n1.startswith(n2) or n2.startswith(n1):
        return True
    ratio = SequenceMatcher(None, n1, n2).ratio()
    if ratio >= 0.75:
        return True
    w1 = set(n1.split())
    w2 = set(n2.split())
    if len(w1 & w2) >= max(len(w1), len(w2)) - 1 and len(w1 & w2) >= 2:
        return True
    return False


def get_code_variants(code_str):
    """Generate potential code variations (e.g., '2136', '02136', '002136')."""
    if not code_str:
        return []
    c = str(code_str).strip()
    norm = c.lstrip("0") or "0"
    variants = [c, norm]
    if len(norm) <= 4:
        variants.append(norm.zfill(4))
    if len(norm) <= 5:
        variants.append(norm.zfill(5))
    if len(norm) <= 6:
        variants.append(norm.zfill(6))
    return list(dict.fromkeys(variants))


def parse_date_dmy(val):
    """Parse date from DD/MM/YYYY or standard ISO formats."""
    if not val or not str(val).strip():
        return None
    val_clean = str(val).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return datetime.strptime(val_clean, fmt).date()
        except ValueError:
            pass
    return None


def parse_person_names(raw_name):
    """
    Split full name into first_name, middle_name, last_name and display name.
    - 1 word: first_name=word, middle_name=None, last_name=None
    - 2 words: first_name=word1, middle_name=None, last_name=word2
    - 3+ words: first_name=word1, middle_name=word2..N-1, last_name=wordN
    """
    if not raw_name or not str(raw_name).strip():
        return "", None, None, ""
    full_name = " ".join(str(raw_name).strip().split())
    words = full_name.split()
    if len(words) == 1:
        first_name = words[0][:50]
        middle_name = None
        last_name = None
    elif len(words) == 2:
        first_name = words[0][:50]
        middle_name = None
        last_name = words[1][:50]
    else:
        first_name = words[0][:50]
        middle_name = " ".join(words[1:-1])[:75]
        last_name = words[-1][:50]
    return first_name, middle_name, last_name, full_name[:100]


def parse_gender_id(val):
    """Map gender string to Gender ID: 1 for Male, 2 for Female."""
    if not val:
        return None
    v = str(val).strip().lower()
    if v in ("male", "m", "laki-laki", "pria", "1"):
        return 1
    elif v in ("female", "f", "perempuan", "wanita", "2"):
        return 2
    return None


def deduplicate_existing_employees(stdout, style, is_dry_run=False):
    """
    Finds and merges duplicate Employee records in DB where:
    - Code matches (normalized, ignoring leading zeros like 02136 and 2136)
    - AND Name matches
    Preserves all FK relations and purges redundant duplicate rows.
    """
    stdout.write(style.NOTICE("🔍 Scanning database for existing duplicate employee records..."))
    all_emp = list(Employee.objects.filter(deleted=False).select_related("person").order_by("id"))
    clusters = []
    assigned = set()

    for i, e1 in enumerate(all_emp):
        if e1.id in assigned:
            continue
        cluster = [e1]
        assigned.add(e1.id)
        c1 = str(e1.code).strip().lstrip("0") or "0"
        for j in range(i + 1, len(all_emp)):
            e2 = all_emp[j]
            if e2.id in assigned:
                continue
            c2 = str(e2.code).strip().lstrip("0") or "0"
            if c1 == c2 and is_name_match(e1.name, e2.name):
                cluster.append(e2)
                assigned.add(e2.id)
        clusters.append(cluster)

    dup_clusters = [c for c in clusters if len(c) > 1]
    if not dup_clusters:
        stdout.write(style.SUCCESS("✨ No duplicate employee records found in database."))
        return 0, 0

    stdout.write(style.WARNING(f"⚠️ Found {len(dup_clusters)} duplicate clusters ({sum(len(c) - 1 for c in dup_clusters)} redundant rows). Merging..."))

    # Discover FK relations to reassign safely
    emp_fk_models = []
    person_fk_models = []
    for model in apps.get_models():
        for f in model._meta.get_fields():
            if f.is_relation and f.many_to_one and f.related_model:
                if f.related_model == Employee:
                    emp_fk_models.append((model, f.name))
                elif f.related_model == Person and model != Employee:
                    person_fk_models.append((model, f.name))

    deleted_emp_count = 0
    deleted_person_count = 0

    for cluster in dup_clusters:
        primary = cluster[0]
        for dup in cluster[1:]:
            # Merge fields into primary
            if dup.email and not primary.email:
                primary.email = dup.email
            if dup.hired and not primary.hired:
                primary.hired = dup.hired
            if dup.user_id and not primary.user_id:
                primary.user_id = dup.user_id

            if not is_dry_run:
                # Reassign Employee FKs
                for m, fn in emp_fk_models:
                    m.objects.filter(**{fn: dup}).update(**{fn: primary})

            # Merge Person details
            if dup.person and primary.person:
                p_dup = dup.person
                p_prim = primary.person
                for field in ["gender_id", "dob", "national_id", "tax_id"]:
                    v = getattr(p_dup, field, None)
                    if v and not getattr(p_prim, field, None):
                        setattr(p_prim, field, v)
                if not is_dry_run:
                    p_prim.save()
                    for m, fn in person_fk_models:
                        m.objects.filter(**{fn: p_dup}).update(**{fn: p_prim})

                    if p_dup.id != p_prim.id:
                        other_emp = Employee.objects.filter(person=p_dup).exclude(id__in=[primary.id, dup.id]).exists()
                        if not other_emp:
                            Person.objects.filter(id=p_dup.id).delete()
                            deleted_person_count += 1
            elif dup.person and not primary.person:
                primary.person = dup.person

            if not is_dry_run:
                Employee.objects.filter(id=dup.id).delete()
            deleted_emp_count += 1

        if not is_dry_run:
            super(Employee, primary).save()

    stdout.write(style.SUCCESS(f"🧹 Cleaned {deleted_emp_count} duplicate employees & {deleted_person_count} duplicate persons."))
    return deleted_emp_count, deleted_person_count


class Command(BaseCommand):
    help = "Sync & upsert employee data from Pro-Int HRCloud JSON (data-employee.json) to Employee & Person models without duplicates."

    def add_arguments(self, parser):
        parser.add_argument(
            "--file",
            type=str,
            default="data-employee.json",
            help="Path to the JSON data file (default: data-employee.json)",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate the sync process without writing changes to the database.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Limit the number of records to process (for testing).",
        )
        parser.add_argument(
            "--no-dedupe",
            action="store_true",
            help="Skip pre-sync deduplication scan of database.",
        )
        parser.add_argument(
            "--dedupe-only",
            action="store_true",
            help="Only run deduplication cleanup on database without syncing JSON file.",
        )

    def handle(self, *args, **options):
        file_path = options["file"]
        is_dry_run = options["dry_run"]
        limit = options["limit"]
        no_dedupe = options["no_dedupe"]
        dedupe_only = options["dedupe_only"]

        if is_dry_run:
            self.stdout.write(self.style.WARNING("🔍 DRY-RUN MODE: No changes will be committed to the database.\n"))

        # Run inside transaction
        try:
            with transaction.atomic():
                # Step 1: Clean existing database duplicates if requested
                if not no_dedupe:
                    deduplicate_existing_employees(self.stdout, self.style, is_dry_run=is_dry_run)

                if dedupe_only:
                    if is_dry_run:
                        transaction.set_rollback(True)
                        self.stdout.write(self.style.WARNING("\nDry-run complete. Database remained unchanged."))
                    else:
                        self.stdout.write(self.style.SUCCESS("\n✅ Deduplication completed successfully!"))
                    return

                # Step 2: Read & Sync JSON file
                if not os.path.exists(file_path):
                    workspace_base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
                    alt_path = os.path.join(workspace_base, file_path)
                    if os.path.exists(alt_path):
                        file_path = alt_path
                    else:
                        raise CommandError(f"File not found: '{file_path}'")

                self.stdout.write(self.style.NOTICE(f"\n📂 Reading data from: {file_path}"))
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        raw_data = json.load(f)
                except Exception as e:
                    raise CommandError(f"Failed to read/parse JSON file: {e}")

                if isinstance(raw_data, dict):
                    if "data" in raw_data and isinstance(raw_data["data"], dict) and "items" in raw_data["data"]:
                        items = raw_data["data"]["items"]
                    elif "items" in raw_data:
                        items = raw_data["items"]
                    elif "data" in raw_data and isinstance(raw_data["data"], list):
                        items = raw_data["data"]
                    else:
                        items = [raw_data]
                elif isinstance(raw_data, list):
                    items = raw_data
                else:
                    raise CommandError("Unexpected JSON format: expected object with 'items' or list.")

                total_input = len(items)
                if limit:
                    items = items[:limit]
                    self.stdout.write(self.style.NOTICE(f"⚡ Processing limited {len(items)} of {total_input} items...\n"))
                else:
                    self.stdout.write(self.style.NOTICE(f"⚡ Processing {total_input} items...\n"))

                valid_gender_ids = set(Gender.objects.values_list("id", flat=True))

                created_employees_count = 0
                updated_employees_count = 0
                created_persons_count = 0
                updated_persons_count = 0
                skipped_count = 0
                errors_count = 0

                for idx, item in enumerate(items, start=1):
                    raw_nip = item.get("NIP")
                    if not raw_nip or not str(raw_nip).strip():
                        self.stdout.write(self.style.WARNING(f"[{idx}] ⚠️ Row missing NIP. Skipped."))
                        skipped_count += 1
                        continue

                    nip = str(raw_nip).strip()
                    code_variants = get_code_variants(nip)
                    raw_nama = item.get("Nama") or ""
                    first_name, middle_name, last_name, display_name = parse_person_names(raw_nama)
                    hired_date = parse_date_dmy(item.get("Tanggal_Masuk"))
                    dob_date = parse_date_dmy(item.get("Tanggal_Lahir"))
                    
                    # Email priority: Email -> Email_2 -> None
                    raw_email = str(item.get("Email") or "").strip()
                    raw_email_2 = str(item.get("Email_2") or "").strip()
                    email_val = raw_email or raw_email_2 or None

                    gender_id = parse_gender_id(item.get("Jenis_Kelamin"))
                    if gender_id not in valid_gender_ids:
                        gender_id = None
                    national_id = str(item.get("No_Identitas") or "").strip()[:20]
                    tax_id = str(item.get("NPWP") or "").strip()[:20]

                    try:
                        # -------------------------------------------------------------
                        # SMART MATCHING:
                        # 1. Check Code variants (e.g. '02136' vs '2136')
                        # 2. Check Name match (handles code reused for different people)
                        # -------------------------------------------------------------
                        code_candidates = list(Employee.objects.filter(deleted=False, code__in=code_variants).select_related("person").order_by("id"))
                        
                        matched_employee = None
                        if code_candidates:
                            for cand in code_candidates:
                                if is_name_match(cand.name, display_name) or (cand.person and is_name_match(cand.person.name, display_name)):
                                    matched_employee = cand
                                    break

                        # Fallback: if not found by code, check exact name in DB
                        if not matched_employee:
                            by_name_candidates = list(Employee.objects.filter(deleted=False, name__iexact=display_name).select_related("person").order_by("id"))
                            if by_name_candidates:
                                matched_employee = by_name_candidates[0]

                        if matched_employee:
                            # --- UPDATE EXISTING EMPLOYEE ---
                            matched_employee.name = display_name or matched_employee.name
                            matched_employee.code = nip
                            if hired_date:
                                matched_employee.hired = hired_date
                            if email_val:
                                matched_employee.email = email_val

                            # Update or create linked Person
                            if matched_employee.person:
                                person = matched_employee.person
                                person.first_name = first_name or person.first_name
                                person.middle_name = middle_name
                                person.last_name = last_name
                                person.name = display_name or person.name
                                if gender_id:
                                    person.gender_id = gender_id
                                if dob_date:
                                    person.dob = dob_date
                                if national_id:
                                    person.national_id = national_id
                                if tax_id:
                                    person.tax_id = tax_id
                                if not is_dry_run:
                                    person.save()
                                updated_persons_count += 1
                            else:
                                person = Person(
                                    first_name=first_name or "Employee",
                                    middle_name=middle_name,
                                    last_name=last_name,
                                    name=display_name,
                                    gender_id=gender_id,
                                    dob=dob_date,
                                    national_id=national_id,
                                    tax_id=tax_id,
                                )
                                if not is_dry_run:
                                    person.save()
                                    matched_employee.person = person
                                created_persons_count += 1

                            if not is_dry_run:
                                super(Employee, matched_employee).save()
                            updated_employees_count += 1

                        else:
                            # --- INSERT NEW EMPLOYEE & PERSON ---
                            person = Person(
                                first_name=first_name or "Employee",
                                middle_name=middle_name,
                                last_name=last_name,
                                name=display_name,
                                gender_id=gender_id,
                                dob=dob_date,
                                national_id=national_id,
                                tax_id=tax_id,
                            )
                            if not is_dry_run:
                                person.save()
                            created_persons_count += 1

                            new_employee = Employee(
                                code=nip,
                                name=display_name,
                                hired=hired_date,
                                email=email_val,
                                person=person,
                            )
                            if not is_dry_run:
                                super(Employee, new_employee).save()
                            created_employees_count += 1

                    except Exception as row_err:
                        errors_count += 1
                        self.stdout.write(
                            self.style.ERROR(f"[{idx}] ❌ Error processing NIP {nip} ({display_name}): {row_err}")
                        )

                if is_dry_run:
                    transaction.set_rollback(True)

        except Exception as tx_err:
            raise CommandError(f"Transaction failed: {tx_err}")

        # Summary output
        self.stdout.write("\n" + "=" * 55)
        self.stdout.write(self.style.SUCCESS("🎉 Synchronization Summary:"))
        self.stdout.write("=" * 55)
        self.stdout.write(f"Total Rows Processed : {len(items)}")
        self.stdout.write(f"Employees Inserted   : {created_employees_count}")
        self.stdout.write(f"Employees Updated    : {updated_employees_count}")
        self.stdout.write(f"People Inserted      : {created_persons_count}")
        self.stdout.write(f"People Updated       : {updated_persons_count}")
        self.stdout.write(f"Skipped Rows         : {skipped_count}")
        self.stdout.write(f"Errors Encountered   : {errors_count}")
        self.stdout.write("=" * 55)

        if is_dry_run:
            self.stdout.write(self.style.WARNING("Dry-run complete. Database remained unchanged."))
        else:
            self.stdout.write(self.style.SUCCESS("✅ All employee & person records synchronized and deduplicated successfully!"))
