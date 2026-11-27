from django.db import connection

tables = [
    "sales_arearegency",
    "sales_salesarea",
    "sales_regionprovince",
]

with connection.cursor() as cursor:
    for table in tables:
        print(f"\nTABLE: {table}")

        constraints = connection.introspection.get_constraints(cursor, table)

        for name, info in constraints.items():
            if info.get("unique"):
                print("Constraint:", name)
                print("Columns:", info.get("columns"))
