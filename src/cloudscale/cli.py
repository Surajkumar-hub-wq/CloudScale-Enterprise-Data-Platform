"""CloudScale CLI: operational entrypoints, simple enough to debug in an interview."""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import psycopg
from .config import database_url, input_dir, project_root
from .generator import generate, generate_late_customer_events
from .ingest import bootstrap, ingest_file
from .quality import validate
from .security import apply_policies, tenant_report

LOG = logging.getLogger("cloudscale")


def _dbt_build():
    root = project_root()
    executable = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    dbt = str(executable) if executable.is_file() else shutil.which("dbt")
    if dbt is None:
        raise RuntimeError("dbt executable not found; install the project dependencies first")
    subprocess.run([
        dbt, "build", "--project-dir", str(root / "dbt"),
        "--profiles-dir", str(root / "dbt")
    ], check=True)


def _audit_start(run_id: uuid.UUID):
    with psycopg.connect(database_url()) as conn:
        conn.execute("INSERT INTO ops.pipeline_runs(run_id,status) VALUES(%s,'running')", (run_id,))


def _audit_finish(run_id: uuid.UUID, status: str, note: str):
    with psycopg.connect(database_url()) as conn:
        conn.execute("UPDATE ops.pipeline_runs SET status=%s, finished_at=now(), note=%s WHERE run_id=%s",
                     (status, note[:1000], run_id))


def run_pipeline(path: Path) -> None:
    bootstrap()
    run_id = uuid.uuid4()
    _audit_start(run_id)
    try:
        for dataset in ("customers", "orders"):
            p = path / f"{dataset}.csv"
            result = ingest_file(p, dataset)
            LOG.info("%s: received=%s inserted=%s quarantined=%s replay_skip=%s",
                     dataset, result.input_rows, result.loaded_rows, result.rejected_rows, result.skipped)
        _dbt_build()
        apply_policies()
        metrics = validate()
        _audit_finish(run_id, "succeeded", json.dumps(metrics))
        LOG.info("Pipeline succeeded run_id=%s quality=%s", run_id, metrics)
    except Exception as exc:
        _audit_finish(run_id, "failed", f"{type(exc).__name__}: {exc}")
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cloudscale", description="CloudScale data platform")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="Generate deterministic synthetic CDC input")
    gen.add_argument("--output", type=Path, default=input_dir())
    gen.add_argument("--customers", type=int, default=60, help="Customers per tenant")
    gen.add_argument("--orders", type=int, default=320, help="Orders per tenant")
    gen.add_argument("--seed", type=int, default=42)
    sub.add_parser("bootstrap", help="Create operational/raw schemas; never wipes data")
    ing = sub.add_parser("ingest", help="Load validated CSV with quarantine and idempotency")
    ing.add_argument("dataset", choices=["customers", "orders"])
    ing.add_argument("file", type=Path)
    sub.add_parser("build", help="Run dbt models + data tests")
    run = sub.add_parser("run", help="Bootstrap -> ingest -> dbt build -> RLS -> quality")
    run.add_argument("--input", type=Path, default=input_dir())
    late = sub.add_parser("demo-late", help="Demonstrate a late-arriving SCD2 change after a normal run")
    late.add_argument("--input", type=Path, default=input_dir())
    sub.add_parser("secure", help="Apply restrictive tenant read policies after dbt rebuild")
    sub.add_parser("validate", help="Independent warehouse invariants")
    report = sub.add_parser("report", help="Query tenant-scoped daily metrics via RLS reader")
    report.add_argument("--tenant", required=True)
    sub.add_parser("publish-aws", help="Optional publish to S3/Redshift; incurs cloud costs")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO, format="%(levelname)s %(message)s")
    if args.command == "generate":
        paths = generate(args.output, args.customers, args.orders, args.seed)
        for path in paths: LOG.info("Generated %s", path)
    elif args.command == "bootstrap":
        bootstrap(); LOG.info("Schemas are ready")
    elif args.command == "ingest":
        result = ingest_file(args.file, args.dataset)
        LOG.info("%s", result)
    elif args.command == "build":
        _dbt_build(); LOG.info("dbt build passed. Run `cloudscale secure` after re-materializing marts.")
    elif args.command == "run":
        run_pipeline(args.input)
    elif args.command == "demo-late":
        late_path = generate_late_customer_events(args.input)
        LOG.info("Generated retroactive customer update: %s", late_path)
        LOG.info("Ingested: %s", ingest_file(late_path, "customers"))
        _dbt_build()
        apply_policies()
        LOG.info("Reconciled late event: %s", validate())
    elif args.command == "secure":
        apply_policies(); LOG.info("Tenant RLS policies applied to marts")
    elif args.command == "validate":
        LOG.info("Warehouse checks: %s", validate())
    elif args.command == "report":
        print(json.dumps(tenant_report(args.tenant), default=str, indent=2))
    elif args.command == "publish-aws":
        from .aws_publish import publish
        LOG.info("Published: %s", publish())
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, RuntimeError, psycopg.Error, subprocess.CalledProcessError) as exc:
        LOG.error("Pipeline operation failed: %s", exc)
        sys.exit(1)


