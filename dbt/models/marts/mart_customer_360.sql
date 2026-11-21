{{ config(materialized='table') }}
WITH totals AS (
    SELECT
        tenant_id, customer_id,
        count(*)::bigint AS lifetime_orders,
        coalesce(sum(net_revenue),0::numeric) AS lifetime_net_revenue,
        max(order_created_at) AS last_order_at
    FROM {{ ref('fct_orders') }}
    GROUP BY tenant_id, customer_id
)
SELECT
    d.tenant_id, d.customer_id, d.segment AS current_segment, d.region,
    coalesce(t.lifetime_orders,0) AS lifetime_orders,
    coalesce(t.lifetime_net_revenue,0)::numeric(18,2) AS lifetime_net_revenue,
    t.last_order_at
FROM {{ ref('dim_customers_scd2') }} d
LEFT JOIN totals t
  ON d.tenant_id = t.tenant_id AND d.customer_id = t.customer_id
WHERE d.is_current
