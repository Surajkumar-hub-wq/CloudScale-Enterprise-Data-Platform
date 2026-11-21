SELECT
    tenant_id, event_id, order_id, customer_id,
    order_total, order_status, occurred_at, ingested_at
FROM {{ source('raw', 'order_events') }}
