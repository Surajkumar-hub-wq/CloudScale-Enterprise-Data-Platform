import pytest
from cloudscale.aws_publish import validate_aws_config, serialize_mart


def test_aws_validation_accepts_plausible_config():
    validate_aws_config("cloudscale-example-private", "arn:aws:iam::123456789012:role/ExampleCopyRole", "ap-south-1")


@pytest.mark.parametrize("bucket,role,region", [
    ("bad;DROP", "arn:aws:iam::123456789012:role/R", "ap-south-1"),
    ("valid-bucket", "role; DROP TABLE", "ap-south-1"),
    ("valid-bucket", "arn:aws:iam::123456789012:role/R", "bad-region"),
])
def test_aws_rejects_bad_sql_identifiers(bucket, role, region):
    with pytest.raises(ValueError):
        validate_aws_config(bucket, role, region)


def test_serialization_csv_is_valid():
    row = dict(tenant_id="north_store", order_date="2026-01-01", orders=2, refunded_orders=0,
               gross_bookings="100.00", net_revenue="100.00", refunded_value="0.00", average_order_value="50.00")
    out = serialize_mart([row])
    assert out.count("\n") == 2
    assert "north_store,2026-01-01,2" in out
