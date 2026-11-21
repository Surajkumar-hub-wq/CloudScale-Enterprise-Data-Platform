from decimal import Decimal
import pytest
from cloudscale.contracts import ContractError, normalize, normalized_payload

CUSTOMER = {
    "tenant_id": "north_store", "event_id": "e1", "customer_id": "C1",
    "name": "Demo User", "email": "DEMO@EXAMPLE.COM", "segment": "vip",
    "region": "North", "occurred_at": "2026-01-01T11:00:00+05:30"
}
ORDER = {
    "tenant_id": "south_store", "event_id": "e2", "order_id": "O1",
    "customer_id": "C1", "order_total": "19.95", "order_status": "placed",
    "occurred_at": "2026-01-01T11:00:00Z"
}


def test_customer_normalization_is_utc():
    row = normalize("customers", CUSTOMER)
    assert row["occurred_at"].hour == 5
    assert row["occurred_at"].minute == 30
    assert row["email"] == "demo@example.com"


def test_order_uses_decimal_not_float():
    row = normalize("orders", ORDER)
    assert row["order_total"] == Decimal("19.95")
    assert '"order_total":"19.95"' in normalized_payload(row)


@pytest.mark.parametrize("change", [
    {"order_total": "-1"}, {"order_total": "nan"},
    {"order_total": "1.234"}, {"order_status": "unknown"},
    {"tenant_id": "north;drop table"}, {"occurred_at": "2026-01-01"},
])
def test_invalid_order_quarantined_by_contract(change):
    with pytest.raises(ContractError):
        normalize("orders", {**ORDER, **change})


def test_missing_header_fails():
    with pytest.raises(ContractError, match="Missing columns"):
        normalize("customers", {"tenant_id": "foo"})
