-- Zero rows required: no gaps requirement; overlaps forbidden for a given customer.
SELECT a.tenant_id, a.customer_id, a.customer_version_key, b.customer_version_key
FROM {{ ref('dim_customers_scd2') }} a
JOIN {{ ref('dim_customers_scd2') }} b
  ON a.tenant_id=b.tenant_id AND a.customer_id=b.customer_id
 AND a.customer_version_key < b.customer_version_key
 AND a.valid_from < b.valid_to AND b.valid_from < a.valid_to
