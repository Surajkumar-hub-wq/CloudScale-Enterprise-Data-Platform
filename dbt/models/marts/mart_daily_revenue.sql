{{ config(materialized='table') }}
SELECT
    tenant_id,
    (order_created_at AT TIME ZONE 'UTC')::date AS order_date,
    count(*)::bigint AS orders,
    count(*) FILTER (WHERE order_status = 'refunded')::bigint AS refunded_orders,
    round(sum(order_total), 2) AS gross_bookings,
    round(sum(net_revenue), 2) AS net_revenue,
    round(coalesce(sum(order_total) FILTER (WHERE order_status = 'refunded'), 0::numeric), 2) AS refunded_value,
    round(avg(order_total), 2) AS average_order_value
FROM {{ ref('fct_orders') }}
GROUP BY tenant_id, (order_created_at AT TIME ZONE 'UTC')::date
