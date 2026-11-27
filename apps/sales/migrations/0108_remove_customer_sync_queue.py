from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("sales", "0107_queue_outlet_customer_sync")]

    operations = [
        migrations.RunSQL(
            sql="""
                UPDATE sales_sellingout so
                SET customer_id = o.customer_id
                FROM sales_outlet o
                JOIN sales_outlet_customer_sync_job job ON job.outlet_id = o.id
                WHERE so.outlet_id = o.id
                  AND so.customer_id IS DISTINCT FROM o.customer_id;

                DROP TRIGGER sales_outlet_customer_sync ON sales_outlet;
                DROP FUNCTION sales_outlet_customer_to_sellingout();
                DROP TABLE sales_outlet_customer_sync_job;
            """,
            reverse_sql="""
                CREATE TABLE sales_outlet_customer_sync_job (
                    outlet_id bigint PRIMARY KEY,
                    created_at timestamptz NOT NULL DEFAULT now()
                );

                CREATE FUNCTION sales_outlet_customer_to_sellingout()
                RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    INSERT INTO sales_outlet_customer_sync_job (outlet_id)
                    VALUES (NEW.id)
                    ON CONFLICT (outlet_id) DO UPDATE SET created_at = now();
                    RETURN NEW;
                END;
                $$;

                CREATE TRIGGER sales_outlet_customer_sync
                AFTER UPDATE OF customer_id ON sales_outlet
                FOR EACH ROW
                WHEN (OLD.customer_id IS DISTINCT FROM NEW.customer_id)
                EXECUTE FUNCTION sales_outlet_customer_to_sellingout();
            """,
        ),
    ]
