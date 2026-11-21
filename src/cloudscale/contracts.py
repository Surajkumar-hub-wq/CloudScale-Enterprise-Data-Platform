"""Strict file contracts; bad rows are quarantined rather than silently dropped.

This is business validation, not a substitute for rigorous PII management or fraud checks.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from typing import Any

ID = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
SEGMENTS = {"consumer", "business", "vip"}
STATUSES = {"placed", "shipped", "cancelled", "refunded"}
DATASETS = {
    "customers": ("tenant_id", "event_id", "customer_id", "name", "email", "segment", "region", "occurred_at"),
    "orders": ("tenant_id", "event_id", "order_id", "customer_id", "order_total", "order_status", "occurred_at"),
}

class ContractError(ValueError):
    """Rejected source row with a human-readable explanation."""


def _id(value: str | None, field: str) -> str:
    v = (value or "").strip()
    if not ID.fullmatch(v):
        raise ContractError(f"{field}: required, 1-64 characters [A-Za-z0-9_-]")
    return v


def _text(value: str | None, field: str, max_length: int = 120) -> str:
    v = (value or "").strip()
    if not v or len(v) > max_length:
        raise ContractError(f"{field}: must be 1-{max_length} characters")
    return v


def _timestamp(value: str | None) -> datetime:
    try:
        dt = datetime.fromisoformat((value or "").strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            raise ValueError("missing UTC offset")
        return dt.astimezone(timezone.utc)
    except ValueError as exc:
        raise ContractError("occurred_at: ISO 8601 timestamp with timezone required") from exc


def _money(value: str | None) -> Decimal:
    try:
        amount = Decimal((value or "").strip())
        if not amount.is_finite() or amount < 0 or amount > 1_000_000 or amount.as_tuple().exponent < -2:
            raise ValueError("invalid amount")
        return amount.quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError) as exc:
        raise ContractError("order_total: 0-1000000, max 2 decimal places") from exc


def normalize(dataset: str, record: dict[str, str]) -> dict[str, Any]:
    if dataset not in DATASETS:
        raise ContractError(f"Unknown dataset: {dataset}")
    absent = set(DATASETS[dataset]) - set(record)
    if absent:
        raise ContractError(f"Missing columns: {', '.join(sorted(absent))}")
    base: dict[str, Any] = {
        "tenant_id": _id(record.get("tenant_id"), "tenant_id"),
        "event_id": _id(record.get("event_id"), "event_id"),
        "occurred_at": _timestamp(record.get("occurred_at")),
    }
    if dataset == "customers":
        base.update(
            customer_id=_id(record.get("customer_id"), "customer_id"),
            name=_text(record.get("name"), "name"),
            email=_text(record.get("email"), "email", 254).lower(),
            segment=_text(record.get("segment"), "segment").lower(),
            region=_text(record.get("region"), "region", 80),
        )
        if "@" not in base["email"] or base["email"].startswith("@"):
            raise ContractError("email: invalid format")
        if base["segment"] not in SEGMENTS:
            raise ContractError(f"segment: expected one of {', '.join(sorted(SEGMENTS))}")
    else:
        base.update(
            order_id=_id(record.get("order_id"), "order_id"),
            customer_id=_id(record.get("customer_id"), "customer_id"),
            order_total=_money(record.get("order_total")),
            order_status=_text(record.get("order_status"), "order_status").lower(),
        )
        if base["order_status"] not in STATUSES:
            raise ContractError(f"order_status: expected one of {', '.join(sorted(STATUSES))}")
    return base


def normalized_payload(value: dict[str, Any]) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
