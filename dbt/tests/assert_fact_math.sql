SELECT order_key
FROM {{ ref('fct_orders') }}
WHERE net_revenue <> CASE WHEN order_status IN ('placed', 'shipped') THEN order_total ELSE 0 END
   OR net_revenue < 0
