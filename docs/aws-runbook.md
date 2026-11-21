# Optional AWS S3 + Redshift Serverless publication runbook

> **Cost warning:** AWS resources can incur charges even while idle. Do not create or leave running Redshift services casually. The local solution works without an AWS account.

1. Create a private S3 bucket in your chosen region with Block Public Access enabled, SSE-S3/SSE-KMS per your policy, and lifecycle/retention rules.
2. Provision Redshift Serverless in the same AWS Region; configure a private VPC/network path and an explicitly authorized DB user.
3. Attach a Redshift-assumable IAM role with `s3:GetObject` on `arn:aws:s3:::YOUR_BUCKET/cloudscale/*` and `s3:ListBucket` limited to the `cloudscale/` prefix. The publishing principal needs only `s3:PutObject` for the prefix.
4. Store AWS credentials through a secure profile/role rather than committed `.env` values. Use password authentication for the example driver only in local/controlled testing; use Secrets Manager or IAM SSO in real environments.
5. Configure `AWS_REGION`, `AWS_BUCKET`, `REDSHIFT_HOST`, `REDSHIFT_DATABASE`, `REDSHIFT_USER`, `REDSHIFT_PASSWORD`, `REDSHIFT_IAM_ROLE_ARN` (see `.env.example`).
6. Install `pip install -e '.[aws]'`; run `cloudscale publish-aws`. This exports the **already-computed daily mart** from local Postgres to CSV S3, uses `COPY` to stage in Redshift, then transactionally replaces the published table. It does **not** execute SCD2/dbt transformations on Redshift.
7. Validate `SELECT count(*) FROM cloudscale.daily_revenue` on Redshift and reconcile by tenant/date with local `analytics.mart_daily_revenue`. Set bucket lifecycle policies and destroy unused cloud infrastructure.

Reference syntax for IAM Role / Redshift COPY: [AWS Redshift COPY docs](https://docs.aws.amazon.com/redshift/latest/dg/r_COPY.html).

**AWS verification status:** This pathway cannot be end-to-end tested without your Redshift resources and permitted credentials. Never claim it was deployed until you actually execute and measure it.

**Tenant warning:** The Redshift published table in this demo is a combined multi-tenant aggregate. It does **not** inherit PostgreSQL RLS policies. Restrict Redshift read grants or add separately audited tenant security before giving any tenant-facing applications access.
