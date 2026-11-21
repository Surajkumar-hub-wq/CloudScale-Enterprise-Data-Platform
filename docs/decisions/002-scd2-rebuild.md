# ADR 002 — Full SCD2 recompute, incremental facts

**Status:** accepted at demonstration scale.

**Context:** Out-of-order events can invalidate effective-dated history. Naive `MERGE` of only latest attributes loses valid-time correctness.

**Decision:** Rebuild customer dimension from append-only source and update affected fact keys incrementally, including the max customer ingestion time in the fact watermark.

**Consequence:** Simpler correctness and reproducible late-arrival semantics, but costly for very large history. A later version would support interval-level incremental recomputation and partition pruning.
