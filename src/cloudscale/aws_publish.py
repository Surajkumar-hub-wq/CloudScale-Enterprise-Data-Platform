"""Optional AWS publication: publish aggregated Postgres mart to S3 + Redshift.

Cloud costs, IAM role setup, networking and deployment are the operator's responsibility.
No infrastructure is created automatically. Redshift is NOT part of the local test suite.
"""
from __future__ import annotations

import csv
import io
import os
import re
from datetime import datetime, timezone
from decimal import Decimal

from .config import database_url

BUCKET_RE = re.compile(r"^[a-z0-9][a-z0-9.-]{2,62}$")
ROLE_RE = re.compile(r"^arn:aws:iam::\d{12}:role/[A-Za-z0-9+=,.@_/-]+$")
REGION_RE = re.compile(r"^[a-z]{2}-[a-z]+-\d$")
FIELDS = ("tenant_id", "order_date", "orders", "refunded_orders", "gross_bookings", "net_revenue", "refunded_value", "average_order_value")


def validate_aws_config(bucket: str, role_arn: str, region: str) -> None:
    if not BUCKET_RE.fullmatch(bucket) or ".." in bucket or ".-" in bucket or "-." in bucket:
        raise ValueError("AWS_BUCKET must be a valid S3 bucket name")
    if not ROLE_RE.fullmatch(role_arn):
        raise ValueError("REDSHIFT_IAM_ROLE_ARN must be an IAM role ARN")
    if not REGION_RE.fullmatch(region):
        raise ValueError("AWS_REGION must look like ap-south-1")


def serialize_mart(rows: list[dict]) -> str:
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({name: row[name] for name in FIELDS})
    return stream.getvalue()


def publish() -> str:
    """S3 upload then Redshift transaction: COPY into staging, replace published mart.

    Uses fixed SQL identifiers. Dynamic bucket/role values are strictly validated.
    """
    import psycopg
    import boto3
    import redshift_connector
    bucket = os.environ["AWS_BUCKET"]
    role_arn = os.environ["REDSHIFT_IAM_ROLE_ARN"]
    region = os.environ.get("AWS_REGION", "ap-south-1")
    validate_aws_config(bucket, role_arn, region)

    with psycopg.connect(database_url(), row_factory=psycopg.rows.dict_row) as conn:
        rows = conn.execute("SELECT * FROM analytics.mart_daily_revenue ORDER BY tenant_id, order_date").fetchall()
    if not rows:
        raise RuntimeError("Refusing to publish an empty mart")
    data = serialize_mart(rows)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    key = f"cloudscale/mart_daily_revenue/{stamp}/part-000.csv"
    client = boto3.client("s3", region_name=region)
    client.put_object(Bucket=bucket, Key=key, Body=data.encode("utf-8"), ContentType="text/csv")
    s3_uri = f"s3://{bucket}/{key}"

    # Redshift DB user must have table permissions. IAM role must be attached
    # to Redshift and granted S3 GetObject on the prefix.
    conn = redshift_connector.connect(
        host=os.environ["REDSHIFT_HOST"],
        database=os.environ.get("REDSHIFT_DATABASE", "dev"),
        user=os.environ["REDSHIFT_USER"],
        password=os.environ["REDSHIFT_PASSWORD"],
        port=int(os.environ.get("REDSHIFT_PORT", "5439")),
        ssl=True,
    )
    try:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS cloudscale")
            cur.execute("""CREATE TABLE IF NOT EXISTS cloudscale.daily_revenue (
                tenant_id varchar(64), order_date date, orders bigint, refunded_orders bigint,
                gross_bookings decimal(18,2), net_revenue decimal(18,2),
                refunded_value decimal(18,2), average_order_value decimal(18,2)
            )""")
            cur.execute("CREATE TEMP TABLE staged_daily_revenue (LIKE cloudscale.daily_revenue)")
            cur.execute(f"""COPY staged_daily_revenue
                FROM '{s3_uri}' IAM_ROLE '{role_arn}' REGION '{region}'
                CSV IGNOREHEADER 1 DATEFORMAT 'auto'""")
            cur.execute("DELETE FROM cloudscale.daily_revenue")
            cur.execute("INSERT INTO cloudscale.daily_revenue SELECT * FROM staged_daily_revenue")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    return s3_uri
