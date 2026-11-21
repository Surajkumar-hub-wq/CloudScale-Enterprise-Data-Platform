# Security boundary and honest limitations

**Threat model:** An analyst/BI dashboard user must see only the one tenant they are authorized to query; they must not read raw PII or other tenant marts.

- `cloudscale secure` enables row-level security (RLS) on four analytics tables and grants `SELECT` to a `cloudscale_reader` role.
- The policy matches `tenant_id` against `current_setting('app.tenant_id', true)`. Unset tenant defaults to deny all rows.
- `cloudscale report --tenant north_store` runs `SET LOCAL ROLE cloudscale_reader` and sets tenant context in one transaction.
- **This is a demonstration, not authentication.** Any application that accepts arbitrary tenant values without authenticating them is insecure; in production tenant identity must be derived from verified login credentials, not a user-supplied parameter.
- The database owner and PostgreSQL superusers normally bypass RLS. Do not expose the warehouse owner account or grant raw schemas to `cloudscale_reader`.
- If dbt recreates a mart, it also discards its old policy. `cloudscale run` reapplies it automatically after dbt build. A direct `cloudscale build` must be followed by `cloudscale secure`.
- For a hardened deployment, use separate DB owner vs app roles, revoke PUBLIC schema access, `FORCE ROW LEVEL SECURITY` as appropriate, centralized IAM, TLS, secrets management, private networking, audit retention, PII minimization, and least privilege S3 policies.

The integration suite checks that a reader lacking tenant context sees 0 rows and each scoped query returns only its tenant.
