"""Transactional, replay-safe CDC ingestion with quarantine and audit trail."""
from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


from .config import database_url, project_root
from .contracts import DATASETS, ContractError, normalize, normalized_payload


@dataclass(frozen=True)
class IngestResult:
    dataset: str
    file_name: str
    input_rows: int
    loaded_rows: int
    rejected_rows: int
    skipped: bool = False


class EventConflictError(RuntimeError):
    """Same event identity with different normalized content: hard failure."""


def bootstrap() -> None:
    import psycopg
    sql = (project_root() / "sql" / "bootstrap.sql").read_text(encoding="utf-8")
    with psycopg.connect(database_url()) as conn:
        conn.execute(sql)


def parse_file(path: Path, dataset: str):
    """Parse before any DB operations. Preserve source line numbers for auditing."""
    if dataset not in DATASETS:
        raise ValueError(f"dataset must be one of: {', '.join(DATASETS)}")
    accepted: list[tuple[int, dict[str, Any], dict[str, str]]] = []
    rejected: list[tuple[int, str, dict[str, str]]] = []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError("Input is empty; expected a CSV header")
        missing = set(DATASETS[dataset]) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"Missing CSV headers: {', '.join(sorted(missing))}")
        for line, original in enumerate(reader, start=2):
            if None in original:
                rejected.append((line, "Extra CSV columns", original))
                continue
            try:
                data = normalize(dataset, original)
                accepted.append((line, data, original))
            except ContractError as exc:
                rejected.append((line, str(exc), original))
    return accepted, rejected


def ingest_file(path: Path, dataset: str) -> IngestResult:
    import psycopg
    path = path.expanduser().resolve(strict=True)
    if path.stat().st_size > 50 * 1024 * 1024:
        raise ValueError("Single-file demo ingestion limit: 50 MB; use batch partitioning for larger inputs")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    good, bad = parse_file(path, dataset)
    with psycopg.connect(database_url()) as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                # Serializes ingestion for same dataset/hash across workers.
                cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s), hashtext(%s))", (dataset, digest))
                cur.execute(
                    "SELECT ingestion_id FROM ops.ingestion_files WHERE dataset=%s AND sha256=%s",
                    (dataset, digest),
                )
                if cur.fetchone():
                    return IngestResult(dataset, path.name, len(good) + len(bad), 0, 0, True)
                cur.execute(
                    """INSERT INTO ops.ingestion_files
                    (dataset,file_name,sha256,input_rows,loaded_rows,rejected_rows)
                    VALUES(%s,%s,%s,%s,0,0) RETURNING ingestion_id""",
                    (dataset, path.name, digest, len(good) + len(bad)),
                )
                ingestion_id = cur.fetchone()[0]
                for line, reason, original in bad:
                    cur.execute(
                        """INSERT INTO ops.quarantine
                        (ingestion_id,dataset,source_line,tenant_id,reason,raw_record)
                        VALUES (%s,%s,%s,%s,%s,%s::jsonb)""",
                        (ingestion_id,dataset,line,original.get('tenant_id'),reason,
                         json.dumps(original, default=str)),
                    )
                table = "raw.customer_events" if dataset == "customers" else "raw.order_events"
                cols = (["tenant_id", "event_id", "customer_id", "name", "email", "segment", "region", "occurred_at"]
                        if dataset == "customers" else
                        ["tenant_id", "event_id", "order_id", "customer_id", "order_total", "order_status", "occurred_at"])
                cols_sql = ", ".join(cols + ["payload_hash", "ingestion_id"])
                params_sql = ", ".join(["%s"] * (len(cols) + 2))
                sql = f"INSERT INTO {table} ({cols_sql}) VALUES ({params_sql}) ON CONFLICT (tenant_id, event_id) DO NOTHING RETURNING event_id"
                loaded = 0
                for _line, data, _original in good:
                    payload_hash = hashlib.sha256(normalized_payload(data).encode()).hexdigest()
                    params = tuple(data[c] for c in cols) + (payload_hash, ingestion_id)
                    cur.execute(sql, params)
                    if cur.fetchone() is not None:
                        loaded += 1
                    else:
                        cur.execute(
                            f"SELECT payload_hash FROM {table} WHERE tenant_id=%s AND event_id=%s",
                            (data["tenant_id"], data["event_id"]),
                        )
                        existing = cur.fetchone()
                        if existing is None or existing[0] != payload_hash:
                            raise EventConflictError(
                                f"Conflicting event {dataset}/{data['tenant_id']}/{data['event_id']}"
                            )
                cur.execute(
                    "UPDATE ops.ingestion_files SET loaded_rows=%s, rejected_rows=%s, finished_at=now() WHERE ingestion_id=%s",
                    (loaded,len(bad),ingestion_id),
                )
    return IngestResult(dataset, path.name, len(good) + len(bad), loaded, len(bad))
