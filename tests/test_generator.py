from cloudscale.generator import generate
from cloudscale.ingest import parse_file


def test_generator_is_deterministic(tmp_path):
    a = tmp_path / "a"
    b = tmp_path / "b"
    paths_a = generate(a, customers_per_tenant=10, orders_per_tenant=15, seed=17)
    paths_b = generate(b, customers_per_tenant=10, orders_per_tenant=15, seed=17)
    for p, q in zip(paths_a, paths_b):
        assert p.read_bytes() == q.read_bytes()
    good_customers, bad_customers = parse_file(paths_a[0], "customers")
    good_orders, bad_orders = parse_file(paths_a[1], "orders")
    assert len(good_customers) >= 20
    assert len(good_orders) >= 30
    assert not bad_customers and not bad_orders
    assert {event[1]["tenant_id"] for event in good_orders} == {"north_store", "south_store"}


def test_csv_row_quarantine(tmp_path):
    a, _ = generate(tmp_path, customers_per_tenant=5, orders_per_tenant=5)
    with a.open("a") as file:
        file.write("BAD,invalid,C1,Bob,x,vip,North,NOPE\n")
    good, bad = parse_file(a, "customers")
    assert good
    assert len(bad) == 1
    assert "occurred_at" in bad[0][1]



def test_late_event_is_historical_and_changes_segment(tmp_path):
    import csv
    from cloudscale.generator import generate_late_customer_events
    generate(tmp_path, customers_per_tenant=20, orders_per_tenant=50)
    path = generate_late_customer_events(tmp_path)
    rows = list(csv.DictReader(path.open()))
    assert len(rows) == 2
    assert {r["tenant_id"] for r in rows} == {"north_store", "south_store"}
    assert all(r["occurred_at"].startswith("2026-01-13") for r in rows)
    assert all("retroactive_update" in r["event_id"] for r in rows)
