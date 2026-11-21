-- Demonstrate default-deny RLS (run as the local warehouse owner after `cloudscale secure`).
-- Query as the reader role only. Use a trusted tenant value derived from authentication in production.
BEGIN;
SET LOCAL ROLE cloudscale_reader;
SELECT count(*) AS rows_without_tenant FROM analytics.mart_daily_revenue; -- 0
SELECT set_config('app.tenant_id', 'north_store', true);
SELECT tenant_id, order_date, net_revenue
FROM analytics.mart_daily_revenue ORDER BY order_date DESC LIMIT 10;
COMMIT;
