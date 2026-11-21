# CloudScale interview guide (know these answers, don't memorize slogans)

**Why PostgreSQL locally rather than only a cloud screenshot?**
A repeatable warehouse demo lets reviewers verify data contracts, relational modeling and query plans without spending AWS money. Redshift is an optional publishing target; the warehouse modeling remains in Postgres for local runs.

**Why SCD Type 2?**
Customer attributes change, and marketing may want segment-at-purchase rather than today's segment. Late-arriving events are replayed into deterministic effective intervals.

**What does idempotency mean here?**
The same CSV SHA is skipped after ingestion; the same event ID with the same canonical data is a no-op. An event-ID collision with differing content fails the transaction rather than overwriting history. It's not network-level exactly-once delivery.

**How is incremental processing handled?**
Order fact rows are upserted with `delete+insert` by deterministic `order_key`. A source-ingested-at watermark and overlap picks changed orders. Customer changes bump an affected order's derived watermark so historical joins refresh.

**Why separate event time and ingestion time?**
Business state follows event time; watermarking follows ingestion time. This deals with out-of-order delivery differently from stale business events.

**How is tenant isolation implemented?**
Composite IDs prevent cross-tenant facts/dim links; PostgreSQL RLS restricts non-owner reads. The caller must first authenticate and derive its tenant ID securely in any real deployment.

**What are real limitations?**
- This demo uses CSV events, not Debezium CDC from OLTP.
- Raw ingestion loops rows (50 MB cap), not a distributed loader.
- SCD2 dimensions rebuild on each run; hundreds of millions of rows would need incremental history management.
- AWS publisher not tested on a live account by the author of the initial reference code.
- Tests and EXPLAIN benchmarks must be run in your own environment before citing their results.

**Sample thought experiment:** How do you isolate a tenant with hundreds of millions of orders? Discuss physical partitioning, RBAC/RLS, retention, watermark tracking, tenant quotas, and query cost rather than only changing an index.
