SELECT f.order_key
FROM {{ ref('fct_orders') }} f
LEFT JOIN {{ ref('dim_customers_scd2') }} d ON f.customer_version_key=d.customer_version_key
WHERE d.customer_version_key IS NULL
  OR d.tenant_id <> f.tenant_id OR d.customer_id <> f.customer_id
  OR f.order_created_at < d.valid_from OR f.order_created_at >= d.valid_to
