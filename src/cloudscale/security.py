"""Tenant RLS for downstream SELECT access via a deliberately restricted DB role.

Security boundary: only non-owner/non-superuser reads under cloudscale_reader are enforced.
A warehouse owner can bypass RLS. Do not expose the owner credentials to application users.
"""
from __future__ import annotations

import psycopg
from .config import database_url

TABLES = ("dim_customers_scd2", "fct_orders", "mart_daily_revenue", "mart_customer_360")


def apply_policies() -> None:
    with psycopg.connect(database_url()) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("""
                    DO $$ BEGIN
                      IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='cloudscale_reader') THEN
                        CREATE ROLE cloudscale_reader NOLOGIN;
                      END IF;
                    END $$;
                """)
                cur.execute("GRANT USAGE ON SCHEMA analytics TO cloudscale_reader")
                for name in TABLES:
                    cur.execute(f"GRANT SELECT ON analytics.{name} TO cloudscale_reader")
                    cur.execute(f"ALTER TABLE analytics.{name} ENABLE ROW LEVEL SECURITY")
                    cur.execute(f"DROP POLICY IF EXISTS tenant_reader_policy ON analytics.{name}")
                    cur.execute(f"""CREATE POLICY tenant_reader_policy ON analytics.{name}
                       FOR SELECT TO cloudscale_reader
                       USING (tenant_id = current_setting('app.tenant_id', true))""")
                # Reproducible query patterns for explain-plan comparisons; indexes
                # are re-created because dbt's table rebuild drops old indexes.
                cur.execute("CREATE INDEX IF NOT EXISTS ix_cloudscale_fact_tenant_date ON analytics.fct_orders (tenant_id, order_created_at)")
                cur.execute("CREATE INDEX IF NOT EXISTS ix_cloudscale_dim_tenant_history ON analytics.dim_customers_scd2 (tenant_id, customer_id, valid_from)")
                cur.execute("CREATE INDEX IF NOT EXISTS ix_cloudscale_mart_daily_tenant_day ON analytics.mart_daily_revenue (tenant_id, order_date)")
                cur.execute("CREATE INDEX IF NOT EXISTS ix_cloudscale_mart_customer_tenant ON analytics.mart_customer_360 (tenant_id, customer_id)")
                # Local development allows SET ROLE demonstration. In real deployments
                # grant membership to a separate, non-owner application login instead.
                cur.execute("GRANT cloudscale_reader TO CURRENT_USER")


def tenant_report(tenant: str) -> list[dict]:
    if not tenant:
        raise ValueError("A non-empty tenant is required")
    with psycopg.connect(database_url()) as conn:
        with conn.transaction():
            with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
                cur.execute("SET LOCAL ROLE cloudscale_reader")
                cur.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant,))
                cur.execute("""
                    SELECT tenant_id, order_date, orders, net_revenue, refunded_value, average_order_value
                    FROM analytics.mart_daily_revenue ORDER BY order_date DESC LIMIT 30
                """)
                return cur.fetchall()
