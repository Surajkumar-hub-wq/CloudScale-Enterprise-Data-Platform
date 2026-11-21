# Architecture and data flow

## Local reference architecture

```mermaid
flowchart LR
    A["Synthetic CDC CSVs<br/>2 store tenants"] --> B["Python contract validation"]
    B -->|valid| C[("PostgreSQL raw append-only events")]
    B -->|invalid| Q[("ops.quarantine + audit")]
    C --> D["dbt staging views"]
    D --> E["SCD2 customer history"]
    D --> F["Incremental order facts"]
    E --> F
    F --> G["Daily revenue / Customer 360 marts"]
    G --> R["Postgres read role + RLS"]
    G -.->|optional only| S["S3 CSV snapshot"]
    S -.-> W["Redshift COPY & atomic publish"]
    H["Airflow 3 optional"] --> B
    H --> D
```

## Data contracts and grain

- `raw.customer_events` grain: `(tenant_id, event_id)`, immutable events.
- `raw.order_events` grain: `(tenant_id, event_id)`, immutable order state changes.
- `dim_customers_scd2`: one row per customer attribute version; effective period `[valid_from, valid_to)`.
- `fct_orders`: exactly one row per `(tenant_id, order_id)`, status as of latest source event time.
- `mart_daily_revenue`: one row per `(tenant_id, UTC order_date)`.
- `mart_customer_360`: one row per `(tenant_id, customer_id)` with current attributes.

## Important semantics

- Repeated files with identical hashes are skipped. Repeated events with identical content are accepted as idempotent no-ops. A conflicting repeated event ID causes full input file rollback.
- Bad records are quarantined, rather than triggering total batch rejection. Data counts are logged to `ops.ingestion_files`.
- CSV file inputs are capped at 50 MB to keep demo memory bounded. For terabytes use object-store partition manifests and bulk ingestion.
- Customer history is rebuilt from immutable events to handle late arrival. Order facts are incrementally upserted based on latest raw ingestion timestamps, including customer updates.
- Order creation timestamp is the earliest event; latest order status is selected by event time, not ingest time.
- Multi-tenant modeling uses composite business identity. RLS only applies when queries run as a non-owner role; it does NOT protect raw event tables or privileged owners.

## Trade-offs

- PostgreSQL is a reproducible, low-cost local warehouse. AWS Redshift is **optional** publish-only, not a Redshift-native transformation engine.
- The SCD2 full-table recompute is deliberate for correctness at demo scale; larger volumes need partitioned CDC merge strategy.
- Fact incremental replays a 1-second source ingestion overlap. Production would use durable per-partition source watermarks and reconciliation windows.
- CSV events are trusted only after contract validation; demo does not do authentication, encryption-key management, regulatory PII processing or CDC from an actual OLTP database.
- This is a reference implementation, **not** proven production infrastructure.


## How to prove late-arrival behavior

A new `customers_late.csv` record for each tenant changes a customer segment at an old event time, but is delivered after the initial dbt run. `cloudscale demo-late` recomputes SCD2 intervals, then the incremental fact model also considers `customer_last_ingested_at`. This protects existing order rows from stale segment-at-purchase values when an older customer version is discovered later.
