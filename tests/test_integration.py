"""Opt-in database integration: requires local PostgreSQL + dbt and real environment.
Run: RUN_INTEGRATION=1 pytest -m integration -s
"""
from __future__ import annotations
import os
from pathlib import Path
import pytest

pytestmark = pytest.mark.integration


@pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1")
def test_end_to_end_idempotency_and_rls(tmp_path):
    import psycopg
    from cloudscale.generator import generate
    from cloudscale.ingest import bootstrap, ingest_file
    from cloudscale.cli import _dbt_build
    from cloudscale.security import apply_policies, tenant_report
    from cloudscale.quality import validate
    from cloudscale.config import database_url

    # Test database must be disposable; do not run against a production database.
    assert os.environ.get("CLOUDSCALE_INTEGRATION_DISPOSABLE") == "yes", "Only run against disposable DB"
    customer_path, order_path = generate(tmp_path, customers_per_tenant=8, orders_per_tenant=20, seed=33)
    bootstrap()
    first_c = ingest_file(customer_path, "customers")
    first_o = ingest_file(order_path, "orders")
    assert first_c.loaded_rows > 0 and first_o.loaded_rows > 0
    assert ingest_file(customer_path, "customers").skipped
    assert ingest_file(order_path, "orders").skipped
    _dbt_build()
    apply_policies()
    result = validate()
    assert result["fact_orders"] >= 40
    for tenant in ("north_store", "south_store"):
        data = tenant_report(tenant)
        assert data and {r["tenant_id"] for r in data} == {tenant}
    assert tenant_report("does_not_exist") == []
    # Test absent tenant setting explicitly denies all rows under non-owner role.
    with psycopg.connect(database_url()) as conn:
        with conn.transaction():
            conn.execute("SET LOCAL ROLE cloudscale_reader")
            count = conn.execute("SELECT count(*) FROM analytics.mart_daily_revenue").fetchone()[0]
            assert count == 0
