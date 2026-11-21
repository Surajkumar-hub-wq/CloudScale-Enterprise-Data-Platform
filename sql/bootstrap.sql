-- Initializes durable operational metadata and append-only raw CDC.
-- Never TRUNCATE or drop tables in standard pipeline operation.
CREATE SCHEMA IF NOT EXISTS ops;
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS analytics;

CREATE TABLE IF NOT EXISTS ops.ingestion_files (
    ingestion_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    dataset text NOT NULL CHECK (dataset IN ('customers', 'orders')),
    file_name text NOT NULL,
    sha256 char(64) NOT NULL,
    input_rows integer NOT NULL CHECK (input_rows >= 0),
    loaded_rows integer NOT NULL CHECK (loaded_rows >= 0),
    rejected_rows integer NOT NULL CHECK (rejected_rows >= 0),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (dataset, sha256)
);

CREATE TABLE IF NOT EXISTS ops.quarantine (
    quarantine_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ingestion_id bigint NOT NULL REFERENCES ops.ingestion_files(ingestion_id),
    dataset text NOT NULL,
    source_line integer NOT NULL CHECK (source_line >= 2),
    tenant_id text,
    reason text NOT NULL,
    raw_record jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE(ingestion_id, source_line)
);

CREATE TABLE IF NOT EXISTS ops.pipeline_runs (
    run_id uuid PRIMARY KEY,
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    note text
);

CREATE TABLE IF NOT EXISTS raw.customer_events (
    tenant_id varchar(64) NOT NULL,
    event_id varchar(64) NOT NULL,
    customer_id varchar(64) NOT NULL,
    name varchar(120) NOT NULL,
    email varchar(254) NOT NULL,
    segment varchar(32) NOT NULL,
    region varchar(80) NOT NULL,
    occurred_at timestamptz NOT NULL,
    payload_hash char(64) NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ingestion_id bigint NOT NULL REFERENCES ops.ingestion_files(ingestion_id),
    PRIMARY KEY (tenant_id, event_id)
);
CREATE INDEX IF NOT EXISTS ix_customer_events_entity ON raw.customer_events (tenant_id, customer_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS ix_customer_events_ingested ON raw.customer_events (ingested_at);

CREATE TABLE IF NOT EXISTS raw.order_events (
    tenant_id varchar(64) NOT NULL,
    event_id varchar(64) NOT NULL,
    order_id varchar(64) NOT NULL,
    customer_id varchar(64) NOT NULL,
    order_total numeric(18,2) NOT NULL CHECK (order_total >= 0),
    order_status varchar(20) NOT NULL,
    occurred_at timestamptz NOT NULL,
    payload_hash char(64) NOT NULL,
    ingested_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    ingestion_id bigint NOT NULL REFERENCES ops.ingestion_files(ingestion_id),
    PRIMARY KEY (tenant_id, event_id)
);
CREATE INDEX IF NOT EXISTS ix_order_events_entity ON raw.order_events (tenant_id, order_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS ix_order_events_ingested ON raw.order_events (ingested_at);
