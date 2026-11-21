"""Independent DB assertions in addition to dbt generic and singular tests."""
from __future__ import annotations
import psycopg
from .config import database_url

CHECKS: dict[str, str] = {
    "events_loaded": "SELECT (SELECT count(*) FROM raw.customer_events) + (SELECT count(*) FROM raw.order_events)",
    "fact_orders": "SELECT count(*) FROM analytics.fct_orders",
    "missing_customer_versions": "SELECT count(*) FROM analytics.fct_orders WHERE customer_version_key IS NULL",
    "duplicate_fact_keys": "SELECT count(*) FROM (SELECT order_key FROM analytics.fct_orders GROUP BY 1 HAVING count(*) > 1) x",
    "invalid_fact_revenue": "SELECT count(*) FROM analytics.fct_orders WHERE net_revenue < 0 OR net_revenue > order_total",
    "unknown_fact_status": "SELECT count(*) FROM analytics.fct_orders WHERE order_status NOT IN ('placed','shipped','cancelled','refunded')",
    "revenue_mismatch": """SELECT count(*) FROM (
      SELECT f.tenant_id, (f.order_created_at AT TIME ZONE 'UTC')::date AS day,
             sum(f.net_revenue) AS expected, m.net_revenue AS reported
      FROM analytics.fct_orders f JOIN analytics.mart_daily_revenue m
        ON f.tenant_id=m.tenant_id AND (f.order_created_at AT TIME ZONE 'UTC')::date=m.order_date
      GROUP BY f.tenant_id,(f.order_created_at AT TIME ZONE 'UTC')::date,m.net_revenue
      HAVING sum(f.net_revenue) <> m.net_revenue
      ) q""",
}


def validate() -> dict[str, int]:
    with psycopg.connect(database_url()) as conn:
        result = {name: int(conn.execute(query).fetchone()[0]) for name, query in CHECKS.items()}
    if result["events_loaded"] == 0 or result["fact_orders"] == 0:
        raise RuntimeError("Data quality failed: missing data; run generate/ingest/dbt")
    failures = {k: v for k, v in result.items() if k not in ("events_loaded", "fact_orders") and v != 0}
    if failures:
        raise RuntimeError(f"Data quality failed: {failures}")
    return result
