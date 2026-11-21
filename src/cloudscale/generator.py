"""Deterministic, invented retail CDC data: never uses real customer information."""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

TENANTS = ("north_store", "south_store")


def _time(day: int, hour: int = 12) -> str:
    return (datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=day, hours=hour)).isoformat()


def generate(outdir: Path, customers_per_tenant: int = 60, orders_per_tenant: int = 320, seed: int = 42) -> tuple[Path, Path]:
    if not (5 <= customers_per_tenant <= 10_000 and 5 <= orders_per_tenant <= 100_000):
        raise ValueError("customers and orders must each be between 5 and their respective limits")
    outdir.mkdir(parents=True, exist_ok=True)
    randomizer = random.Random(seed)
    customers: list[dict[str, str]] = []
    orders: list[dict[str, str]] = []
    for tenant in TENANTS:
        for i in range(customers_per_tenant):
            cid = f"C{i:05d}"
            base = {
                "tenant_id": tenant, "customer_id": cid,
                "name": f"Demo Customer {i}", "email": f"demo{i}@{tenant}.example",
                "segment": randomizer.choice(["consumer", "business", "vip"]),
                "region": randomizer.choice(["East", "West", "North", "South"]),
            }
            customers.append({**base, "event_id": f"{tenant}_C_{i}_v1", "occurred_at": _time(0)})
            if i % 9 == 0:
                # Demonstrates historical attribute changes; half arrive after some orders.
                customers.append({**base, "event_id": f"{tenant}_C_{i}_v2", "segment": "vip", "occurred_at": _time(14)})
        for i in range(orders_per_tenant):
            customer = randomizer.randrange(customers_per_tenant)
            amount = f"{randomizer.randint(1500, 50000) / 100:.2f}"
            day = 2 + randomizer.randrange(28)
            base = {
                "tenant_id": tenant, "order_id": f"O{i:06d}", "customer_id": f"C{customer:05d}",
                "order_total": amount, "order_status": "placed",
            }
            orders.append({**base, "event_id": f"{tenant}_O_{i}_created", "occurred_at": _time(day)})
            if i % 11 == 0:
                orders.append({**base, "event_id": f"{tenant}_O_{i}_updated", "order_status": "shipped", "occurred_at": _time(day + 1)})
            elif i % 17 == 0:
                orders.append({**base, "event_id": f"{tenant}_O_{i}_refunded", "order_status": "refunded", "occurred_at": _time(day + 2)})
            elif i % 23 == 0:
                orders.append({**base, "event_id": f"{tenant}_O_{i}_cancelled", "order_status": "cancelled", "occurred_at": _time(day + 1)})
    # Intentionally unsorted input proves models order by event time, not file order.
    randomizer.shuffle(customers)
    randomizer.shuffle(orders)
    cp = outdir / "customers.csv"
    op = outdir / "orders.csv"
    for path, records, keys in (
        (cp, customers, ("tenant_id", "event_id", "customer_id", "name", "email", "segment", "region", "occurred_at")),
        (op, orders, ("tenant_id", "event_id", "order_id", "customer_id", "order_total", "order_status", "occurred_at")),
    ):
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=keys)
            writer.writeheader(); writer.writerows(records)
    return cp, op



def generate_late_customer_events(indir: Path) -> Path:
    """Craft real later-delivered events whose *event times* precede existing orders.

    Use after the original customer/orders files have been ingested and dbt built.
    Change a customer segment at 2026-01-12 while preserving an existing identity.
    """
    customers_path, orders_path = indir / "customers.csv", indir / "orders.csv"
    with customers_path.open(newline="", encoding="utf-8") as fh:
        customers = list(csv.DictReader(fh))
    with orders_path.open(newline="", encoding="utf-8") as fh:
        orders = list(csv.DictReader(fh))
    result = []
    for tenant in TENANTS:
        # Prefer customers with at least one order after the retroactive change.
        recent_ids = {
            row["customer_id"] for row in orders
            if row["tenant_id"] == tenant and row["event_id"].endswith("_created")
            and row["occurred_at"] >= _time(18)
        }
        viable = sorted((row for row in customers
                         if row["tenant_id"] == tenant and row["customer_id"] in recent_ids
                         and row["event_id"].endswith("_v1")
                         and int(row["customer_id"][1:]) % 9 != 0),
                        key=lambda r: r["customer_id"])
        if not viable:
            raise ValueError("No suitable customer found; generate a larger dataset")
        base = viable[0]
        updated = dict(base)
        updated["event_id"] = f"{tenant}_{base['customer_id']}_retroactive_update"
        updated["segment"] = "business" if base["segment"] == "vip" else "vip"
        updated["occurred_at"] = _time(12)
        result.append(updated)
    dest = indir / "customers_late.csv"
    with dest.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=("tenant_id", "event_id", "customer_id", "name", "email", "segment", "region", "occurred_at"))
        writer.writeheader(); writer.writerows(result)
    return dest
