# Data contracts

Input is strict UTF-8 CSV with RFC3339 timestamps carrying a UTC offset.

## Customers (`customers.csv`)
`tenant_id,event_id,customer_id,name,email,segment,region,occurred_at`

`segment`: `consumer|business|vip`; `occurred_at`: ISO-8601 with offset; IDs limited to ASCII letters/digits/`_`/`-` (1–64 chars). Sample names/emails are synthetic only.

## Orders (`orders.csv`)
`tenant_id,event_id,order_id,customer_id,order_total,order_status,occurred_at`

`order_status`: `placed|shipped|cancelled|refunded`; amount is nonnegative decimal with at most two fractional digits, not float.

## Event-time handling

Customer changes are sequenced by `occurred_at`; exact timestamp ties are broken with `event_id` (deterministic but not semantically guaranteed). A change in customer attributes creates an SCD2 version. Identical consecutive attribute values do not.

Order events are full state snapshots; the newest state by `occurred_at` wins. `order_total` can change with a later event. For refund revenue, the demo treats refunded order net revenue as zero; it is not a full accounting ledger with partial refunds, taxes, or FX conversions.

## Quarantine policies

Invalid rows go into `ops.quarantine` with source line, reason and original row. A file can partially succeed; remediation requires corrected rows with new event IDs or corrected content for not-yet-accepted events. Conflicting re-use of an accepted event ID triggers a hard failure and rollback of that new file.

## Observability / governance

Operators can inspect `ops.ingestion_files`, `ops.quarantine`, `ops.pipeline_runs`. Raw contains demo email addresses. For real data: tokenize personal information and restrict access before ingesting sensitive fields.
