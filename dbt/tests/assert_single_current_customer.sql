SELECT tenant_id, customer_id
FROM {{ ref('dim_customers_scd2') }}
GROUP BY tenant_id, customer_id
HAVING sum(CASE WHEN is_current THEN 1 ELSE 0 END) <> 1
