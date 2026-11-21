SELECT
    tenant_id, event_id, customer_id, name, email, segment, region,
    occurred_at, ingested_at,
    md5(concat_ws('|', name, email, segment, region)) AS attribute_hash
FROM {{ source('raw', 'customer_events') }}
