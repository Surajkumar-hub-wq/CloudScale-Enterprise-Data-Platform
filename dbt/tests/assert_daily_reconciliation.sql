WITH fact AS (
 SELECT tenant_id, (order_created_at AT TIME ZONE 'UTC')::date AS order_date,
        count(*) AS orders, sum(net_revenue) AS net_revenue
 FROM {{ ref('fct_orders') }}
 GROUP BY 1,2
)
SELECT coalesce(f.tenant_id,m.tenant_id) AS tenant_id,
       coalesce(f.order_date,m.order_date) AS order_date
FROM fact f FULL OUTER JOIN {{ ref('mart_daily_revenue') }} m
 ON f.tenant_id=m.tenant_id AND f.order_date=m.order_date
WHERE f.tenant_id IS NULL OR m.tenant_id IS NULL OR f.orders<>m.orders OR f.net_revenue<>m.net_revenue
