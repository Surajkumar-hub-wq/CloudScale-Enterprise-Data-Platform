-- Portfolio-ready exploratory SQL; execute in psql after `cloudscale run`.
-- Financial semantics: net_revenue excludes fully refunded/cancelled orders.

-- 1) Monthly tenant revenue and month-on-month growth (window function).
WITH monthly AS (
  SELECT tenant_id, date_trunc('month', order_date)::date AS month,
         sum(net_revenue) AS revenue
  FROM analytics.mart_daily_revenue GROUP BY 1,2
)
SELECT tenant_id, month, revenue,
       lag(revenue) OVER (PARTITION BY tenant_id ORDER BY month) AS previous_month,
       round(100 * (revenue - lag(revenue) OVER (PARTITION BY tenant_id ORDER BY month)) /
          nullif(lag(revenue) OVER (PARTITION BY tenant_id ORDER BY month), 0), 2) AS mom_pct
FROM monthly ORDER BY tenant_id, month;

-- 2) Customer repeat rate per tenant. Denominator = customers who placed at least one order.
SELECT tenant_id,
       count(*) FILTER (WHERE lifetime_orders >= 2) AS repeat_customers,
       count(*) FILTER (WHERE lifetime_orders >= 1) AS buying_customers,
       round(100.0 * count(*) FILTER (WHERE lifetime_orders >= 2) /
          nullif(count(*) FILTER (WHERE lifetime_orders >= 1), 0), 2) AS repeat_rate_pct
FROM analytics.mart_customer_360
GROUP BY tenant_id;

-- 3) Gross bookings != net revenue != profit. No COGS in current data contract.
SELECT tenant_id, sum(gross_bookings) AS gross_bookings,
       sum(net_revenue) AS net_revenue,
       sum(refunded_value) AS refunded_value
FROM analytics.mart_daily_revenue GROUP BY tenant_id;
