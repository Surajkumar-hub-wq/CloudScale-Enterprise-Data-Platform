"""Capture honest EXPLAIN ANALYZE plans; do not present invented performance gains.
Usage: python scripts/benchmark.py [--tenant north_store]
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from datetime import datetime, timezone
import psycopg
from cloudscale.config import database_url

SQL = """SELECT tenant_id, order_date, orders, net_revenue
FROM analytics.mart_daily_revenue
WHERE tenant_id=%s AND order_date>=DATE '2026-01-01'
ORDER BY order_date DESC"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tenant", default="north_store")
    args = parser.parse_args()
    with psycopg.connect(database_url()) as conn:
        result = conn.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + SQL, (args.tenant,)).fetchone()[0][0]
    payload = {
        "captured_at_utc": datetime.now(timezone.utc).isoformat(),
        "environment": "user-local / not an AWS benchmark",
        "tenant": args.tenant,
        "planning_time_ms": result.get("Planning Time"),
        "execution_time_ms": result.get("Execution Time"),
        "plan": result.get("Plan"),
    }
    outdir = Path("docs/benchmarks"); outdir.mkdir(parents=True, exist_ok=True)
    target = outdir / "local-explain.json"
    target.write_text(json.dumps(payload, indent=2, default=str))
    print(f"Measured plan saved: {target} (execution={payload['execution_time_ms']}ms)")


if __name__ == "__main__":
    main()
