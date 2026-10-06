from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("sales", "0106_sellingout_customer_index")]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE TABLE sales_outlet_customer_sync_job (
                    outlet_id bigint PRIMARY KEY,
                    created_at timestamptz NOT NULL DEFAULT now()
                );

                CREATE OR REPLACE FUNCTION sales_outlet_customer_to_sellingout()
                RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    INSERT INTO sales_outlet_customer_sync_job (outlet_id)
                    VALUES (NEW.id)
                    ON CONFLICT (outlet_id) DO UPDATE
                    SET created_at = now();
                    RETURN NEW;
                END;
                $$;
            """,
            reverse_sql="""
                UPDATE sales_sellingout so
                SET customer_id = o.customer_id
                FROM sales_outlet o
                JOIN sales_outlet_customer_sync_job job ON job.outlet_id = o.id
                WHERE so.outlet_id = o.id
                  AND so.customer_id IS DISTINCT FROM o.customer_id;

                CREATE OR REPLACE FUNCTION sales_outlet_customer_to_sellingout()
                RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    UPDATE sales_sellingout
                    SET customer_id = NEW.customer_id
                    WHERE outlet_id = NEW.id
                      AND customer_id IS DISTINCT FROM NEW.customer_id;
                    RETURN NEW;
                END;
                $$;

                DROP TABLE sales_outlet_customer_sync_job;
            """,
        ),
    ]
