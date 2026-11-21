"""Optional Airflow 3 DAG; calls the same CLI used by local runs.

Source CSV is expected to arrive before schedule; DAG never generates synthetic
production data. Airflow standalone here is a local demonstration only.
"""
from __future__ import annotations
from datetime import datetime
import subprocess
from airflow.sdk import dag, task


def command(*args):
    subprocess.run(["cloudscale", *args], check=True, cwd="/opt/cloudscale")


@dag(dag_id="cloudscale_daily_warehouse", schedule="@daily", start_date=datetime(2026, 1, 1), catchup=False,
     description="CDC ingest, dbt build, tenant security, quality gates")
def cloudscale_daily_warehouse():
    @task
    def ingest_customers():
        command("bootstrap")
        command("ingest", "customers", "/opt/cloudscale/data/incoming/customers.csv")

    @task
    def ingest_orders():
        command("ingest", "orders", "/opt/cloudscale/data/incoming/orders.csv")

    @task
    def transform():
        command("build")

    @task
    def policies():
        command("secure")

    @task
    def check():
        command("validate")

    a = ingest_customers()
    b = ingest_orders()
    c = transform()
    d = policies()
    e = check()
    a >> b >> c >> d >> e


cloudscale_daily_warehouse()
