from django.db import connection
from django.db.migrations.loader import MigrationLoader
from django.db.migrations.operations.fields import AddField

loader = MigrationLoader(connection)
migration = loader.disk_migrations[("sales", "0002_initial")]

state = loader.project_state([
    ("sales", "0089_alter_rawaplso_groupprod_alter_rawaplso_kode_kota_and_more")
])

existing = []
missing = []
errors = []

with connection.cursor() as cursor:
    for operation in migration.operations:
        if not isinstance(operation, AddField):
            continue

        try:
            model = state.apps.get_model("sales", operation.model_name)
            table = model._meta.db_table

            field = operation.field
            column = field.db_column or (
                operation.name + "_id"
                if field.is_relation
                else operation.name
            )

            columns = {
                col.name
                for col in connection.introspection.get_table_description(cursor, table)
            }

            if column in columns:
                existing.append(f"{table}.{column}")
            else:
                missing.append(f"{table}.{column}")

        except Exception as e:
            errors.append(f"{operation.model_name}.{operation.name}: {e}")

print("DATABASE:", connection.settings_dict["NAME"])
print("TOTAL OPERASI:", len(migration.operations))
print("KOLOM SUDAH ADA:", len(existing))
print("KOLOM BELUM ADA:", len(missing))
print("GAGAL DIPERIKSA:", len(errors))

print("\nKOLOM BELUM ADA:")
for item in missing:
    print("-", item)

print("\nERROR PEMERIKSAAN:")
for item in errors:
    print("-", item)
