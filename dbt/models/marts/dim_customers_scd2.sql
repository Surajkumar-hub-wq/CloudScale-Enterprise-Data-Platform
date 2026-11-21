{{ config(materialized='table') }}
-- SCD2 recalculated from immutable CDC. This handles out-of-order/late customer events.
-- If same customer+timestamp has several events, the greatest event_id wins deterministically.
WITH same_instant AS (
    SELECT *, row_number() OVER (
        PARTITION BY tenant_id, customer_id, occurred_at
        ORDER BY event_id DESC
    ) AS rn
    FROM {{ ref('stg_customer_events') }}
), sequenced AS (
    SELECT *, lag(attribute_hash) OVER (
        PARTITION BY tenant_id, customer_id ORDER BY occurred_at, event_id
    ) AS previous_hash
    FROM same_instant WHERE rn = 1
), changes AS (
    SELECT * FROM sequenced
    WHERE previous_hash IS NULL OR attribute_hash <> previous_hash
), history AS (
    SELECT
        tenant_id, customer_id, name, email, segment, region,
        occurred_at AS valid_from,
        lead(occurred_at, 1, 'infinity'::timestamptz) OVER (
            PARTITION BY tenant_id, customer_id ORDER BY occurred_at, event_id
        ) AS valid_to,
        lead(occurred_at) OVER (
            PARTITION BY tenant_id, customer_id ORDER BY occurred_at, event_id
        ) IS NULL AS is_current,
        ingested_at
    FROM changes
)
SELECT
    md5(tenant_id || ':' || customer_id || ':' || valid_from::text) AS customer_version_key,
    tenant_id, customer_id, name, email, segment, region,
    valid_from, valid_to, is_current, ingested_at
FROM history
