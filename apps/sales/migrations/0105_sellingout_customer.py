import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("sales", "0104_merge_20260918_1419"),
    ]

    operations = [
        migrations.AddField(
            model_name="sellingout",
            name="customer",
            field=models.ForeignKey(
                to="sales.customer",
                on_delete=django.db.models.deletion.SET_NULL,
                null=True,
                blank=True,
                db_index=False,
                verbose_name="Customer",
            ),
        ),
        migrations.RunSQL(
            sql="""
                CREATE FUNCTION sales_sellingout_customer_from_outlet() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.outlet_id IS NULL THEN
                        NEW.customer_id := NULL;
                    ELSE
                        SELECT customer_id INTO NEW.customer_id
                        FROM sales_outlet WHERE id = NEW.outlet_id;
                    END IF;
                    RETURN NEW;
                END;
                $$;

                CREATE TRIGGER sales_sellingout_customer_sync
                BEFORE INSERT OR UPDATE OF outlet_id ON sales_sellingout
                FOR EACH ROW EXECUTE FUNCTION sales_sellingout_customer_from_outlet();

                CREATE FUNCTION sales_outlet_customer_to_sellingout() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    UPDATE sales_sellingout
                    SET customer_id = NEW.customer_id
                    WHERE outlet_id = NEW.id
                      AND customer_id IS DISTINCT FROM NEW.customer_id;
                    RETURN NEW;
                END;
                $$;

                CREATE TRIGGER sales_outlet_customer_sync
                AFTER UPDATE OF customer_id ON sales_outlet
                FOR EACH ROW
                WHEN (OLD.customer_id IS DISTINCT FROM NEW.customer_id)
                EXECUTE FUNCTION sales_outlet_customer_to_sellingout();
            """,
            reverse_sql="""
                DROP TRIGGER sales_outlet_customer_sync ON sales_outlet;
                DROP FUNCTION sales_outlet_customer_to_sellingout();
                DROP TRIGGER sales_sellingout_customer_sync ON sales_sellingout;
                DROP FUNCTION sales_sellingout_customer_from_outlet();
            """,
        ),
    ]
