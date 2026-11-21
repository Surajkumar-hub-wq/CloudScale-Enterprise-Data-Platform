{{ config(materialized='incremental', incremental_strategy='delete+insert', unique_key='order_key', on_schema_change='sync_all_columns') }}
-- A changed customer event reprocesses all affected orders to restore point-in-time joins.
-- 1 second overlap protects equal wall-clock ingestion timestamps during an overlapping run.
WITH order_states AS (
    SELECT
        tenant_id, event_id, order_id, customer_id,
        order_total, order_status, occurred_at, ingested_at,
        row_number() OVER (
            PARTITION BY tenant_id, order_id ORDER BY occurred_at DESC, event_id DESC
        ) AS rn,
        min(occurred_at) OVER (PARTITION BY tenant_id, order_id) AS order_created_at,
        max(ingested_at) OVER (PARTITION BY tenant_id, order_id) AS order_last_ingested_at
    FROM {{ ref('stg_order_events') }}
), current_state AS (
    SELECT * FROM order_states WHERE rn = 1
), customer_ingestion AS (
    SELECT tenant_id, customer_id, max(ingested_at) AS customer_last_ingested_at
    FROM {{ ref('stg_customer_events') }}
    GROUP BY tenant_id, customer_id
), enriched AS (
    SELECT o.*,
           d.customer_version_key, d.segment AS segment_at_purchase,
           greatest(o.order_last_ingested_at, coalesce(ci.customer_last_ingested_at, 'epoch'::timestamptz)) AS source_ingested_at
    FROM current_state o
    LEFT JOIN customer_ingestion ci
      ON o.tenant_id = ci.tenant_id AND o.customer_id = ci.customer_id
    LEFT JOIN {{ ref('dim_customers_scd2') }} d
      ON o.tenant_id = d.tenant_id
     AND o.customer_id = d.customer_id
     AND o.order_created_at >= d.valid_from AND o.order_created_at < d.valid_to
)
SELECT
    md5(tenant_id || ':' || order_id) AS order_key,
    tenant_id, order_id, customer_id, customer_version_key, segment_at_purchase,
    order_created_at, occurred_at AS latest_status_at,
    order_status, order_total,
    CASE WHEN order_status IN ('placed', 'shipped') THEN order_total ELSE 0::numeric END AS net_revenue,
    source_ingested_at
FROM enriched
{% if is_incremental() %}
WHERE source_ingested_at >= (
    SELECT coalesce(max(source_ingested_at) - interval '1 second', 'epoch'::timestamptz)
    FROM {{ this }}
)
{% endif %}
