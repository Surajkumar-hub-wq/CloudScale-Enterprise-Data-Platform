# ADR 001 — Reproducible local warehouse first

**Status:** accepted for demo.

**Context:** Cloud warehouses cost money and can be inaccessible to recruiters. A portfolio must run without cloud credentials.

**Decision:** Implement core ingestion, CDC, dimension history and marts in PostgreSQL 16 + dbt. Provide an optional AWS S3 → Redshift mart publisher rather than silently claiming equivalent engines.

**Consequence:** Local tests can prove data-model behavior; Redshift differences and cost/performance require separate real cloud verification.
