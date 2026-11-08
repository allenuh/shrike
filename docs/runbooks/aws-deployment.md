# Optional AWS deployment runbook

Status: configuration and local/mock validation only. **No AWS provisioning,
account bootstrap, Terraform apply, image publication or paid deployment has been
performed or authorized.** All cloud procedures below are unperformed operator
steps requiring separate explicit approval. There is no Terraform-apply workflow.

## Topology and boundaries

The [accepted decision](../adr/0008-optional-aws-deployment.md) keeps the modular
backend/worker, durable PostgreSQL outbox, mock AI and independent report-only
GitHub publication. Use Shrike names throughout. Region: us-east-1.

```mermaid
flowchart LR
    U[Browser / GitHub] -->|ACM HTTPS| L[Public ALB: 2 AZs]
    L -->|HTTPS 8443| W[Next.js + TLS proxy: private Fargate]
    L -->|HTTPS 8443| A[FastAPI + TLS proxy: private Fargate]
    W -->|HTTPS via ALB| A
    A -->|verify-full TLS| P[(Isolated Single-AZ RDS PostgreSQL 17)]
    D[Outbox dispatcher: private Fargate] --> P
    D -->|TLS / IAM| R[(Isolated Redis OSS 7.1)]
    C[Celery worker: private Fargate] --> R
    C --> P
    C -->|UUID-only versioned SSM document| S[Private EC2 scanner: ASG 1]
    C -->|S3 gateway endpoint| B[(Encrypted temporary S3)]
    S --> B
    S --> X[Non-root Ruff: no network, mounts or credentials]
    A & W & C & D --> O[Loopback OTel collectors: CloudWatch / X-Ray]
```

Two AZs meet ALB/subnet-group requirements; application tasks, data and scanner
initially run in AZa. One NAT supports outbound HTTPS. No public task/data/scanner
IP, scanner ingress, SSH, ECS Exec or Docker socket in Fargate. The existing Ruff
sandbox needs host Docker capabilities [unsupported by Fargate](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-tasks-services.html).
The scanner gets no GitHub, database or model credential. Its fixed SSM document
accepts a validated UUID only; source travels in bounded encrypted S3 objects.

The ALB encrypts target connections but [does not validate target certificates](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html).
Task-local ephemeral certificates are regenerated for each task; renew by
releasing/restarting before their 30-day expiry. Network/security-group isolation
provides the origin boundary. API authentication and repository authorization
remain mandatory even through the frontend proxy. GitHub OAuth sessions stay
server managed; no tokens or provider secrets are placed in the browser bundle.

## Reproduce local checks

Prerequisites: Python 3.12, uv 0.13.7, Node 26.3.0/npm, Linux Docker engine/Compose,
and the already authorized trusted pinned tooling. Versions/checksums are in
`infra/tools/versions.json`; actions and images use immutable commit/digest pins.
Existing local Compose and `npm start` remain usable; standalone Next output is
enabled only by `SHRIKE_STANDALONE=true` in the container builder.

```powershell
uv --cache-dir .cache/uv sync --locked --all-packages --all-extras
npm ci --ignore-scripts --prefix apps/web
uv --cache-dir .cache/uv run --locked python scripts/install_terraform.py
uv --cache-dir .cache/uv run --locked python scripts/terraform_checks.py --terraform .cache/phase9/tools/terraform.exe
uv --cache-dir .cache/uv run --locked python scripts/install_actionlint.py
.cache/phase9/tools/actionlint.exe -shellcheck= -pyflakes=
uv --cache-dir .cache/uv run --locked python scripts/verify.py --frontend --output-dir .cache/phase9/checks-UNIQUE
docker build -f infra/docker/backend.Dockerfile -t shrike-backend:phase9 .
docker build -f infra/docker/web.Dockerfile -t shrike-web:phase9 .
docker build -f infra/docker/tls.Dockerfile -t shrike-tls:phase9 .
uv --cache-dir .cache/uv run --locked python scripts/test_containers.py
uv --cache-dir .cache/uv run --locked python scripts/test_collector.py
# Validate without implicitly loading any existing .env file.
Set-Content -LiteralPath .cache/phase9/compose-empty.env -Value '' -NoNewline
$env:SHRIKE_LOCAL_DB_PASSWORD = 'synthetic-compose-password-00001'
$env:SHRIKE_LOCAL_REDIS_PASSWORD = 'synthetic-compose-password-00002'
docker compose --env-file .cache/phase9/compose-empty.env config --quiet
Remove-Item Env:SHRIKE_LOCAL_DB_PASSWORD, Env:SHRIKE_LOCAL_REDIS_PASSWORD
```

Use executable names without `.exe` on Linux. Install Playwright's pinned
Chromium once using `npx --no-install playwright install chromium` inside
`apps/web`; Linux CI also installs its OS prerequisites. Initial downloads use
registries; test providers make no real GitHub/AI/AWS requests. The isolated
container smoke tests migration, non-root/read-only API/web and HTTPS proxies.
The collector check starts/stops the actual pinned collector with networking
disabled; it does not establish CloudWatch/X-Ray export. Full verification writes
machine-readable checks, coverage, quality and browser JSON in an ignored unique
output directory. Add `--benchmarks` for the bounded local workloads documented
in [PERFORMANCE.md](../PERFORMANCE.md); these are not AWS benchmarks.

## Approval and bootstrap sequence (unperformed)

1. Obtain approval for a specific account, environment, cost ceiling and resources
   in the [inventory](../../infra/terraform/README.md). Confirm regional engine/node
   availability, quotas and the [cost assumptions](../AWS_COSTS.md). Use an operator
   AWS IAM Identity Center/federated session, never long-lived keys. Install a
   verified AWS CLI v2 separately if using the CLI examples. Do not pass secrets
   in shell arguments or enable shell tracing/debug logs.
2. Create restricted copies of `bootstrap/environment.example.tfvars` and backend
   examples outside Git. Bootstrap defaults to ignored local state; run init and
   review a saved bootstrap plan with the approved account. Applying that plan
   is a separate operator action, never automatic. It creates only state/assets,
   four immutable ECR repositories and scoped OIDC roles. If the account already
   has GitHub's OIDC provider, set its existing ARN; share that provider across
   environments rather than creating a duplicate. Protect the initial local
   state/backup. After approved bootstrap, copy `backend.tf.example` to ignored
   `backend.local.tf`, then use `terraform init -migrate-state` with the filled
   `state.example.tfbackend` copy. Verify encrypted/versioned remote state and
   native S3 lockfile exclusion before removing any restricted local backup.
3. Configure GitHub environments `shrike-demo`/`shrike-production`: required
   reviewers, main-only deployment branch restrictions, prevent self approval,
   and protection against bypass where supported. Protect `main` and workflow
   changes. Set environment `AWS_ACCOUNT_ID` and repository `AWS_CLOUD_ENABLED`
   only after approval. Without those protected-environment restrictions the
   exact OIDC environment subject alone does not establish main-branch review.
   PR CI has `contents:read` only and receives no AWS credentials. Publish/deploy
   jobs are manually dispatched on main and use separate exact-subject OIDC roles;
   neither can read application secrets or pass the privileged bootstrap role.
4. Dispatch **Publish approved release artifacts** for the approved environment
   on the reviewed main commit. This builds trusted Shrike backend/web/TLS images,
   mirrors pinned Ruff, uploads checksummed agent and packaged cleanup SDK, and
   retains `releases/<commit>/manifest.json`. It does not deploy services. Reusing
   an existing immutable tag fails closed. For a partial publish, investigate and
   retain existing artifacts; use a new reviewed commit, never overwrite tags.
5. Fill a restricted environment `.tfvars` from its safe example using manifest
   digests/checksums, existing public Route53 zone and dashboard/API names,
   GitHub App ID/public client ID, and a unique final snapshot name. Select and
   pin a verified Amazon-owned x86_64 AL2023 AMI in this region with current SSM
   agent supporting ENV_VAR parameters; record AMI/release/patch verification.
   The AMI and user-data package bootstrap have not been tested on EC2. Keep
   `runtime_enabled=false`, `alerts_enabled=false` initially. The default example
   placeholders are not a deployable configuration.
6. Initialize that root using its approved encrypted S3 backend and distinct
   state key. Run a real authenticated plan, review IAM, resources, costs, deletes
   and source checksums, then obtain approval for that exact plan before an
   operator applies it. Even with zero application tasks this creates paid
   database/cache/NAT/ALB/scanner resources. No provisioned environment exists
   until this step succeeds. Do not commit state, plans, backend configs or real
   `.tfvars`. Retain audit evidence privately.

## Secrets, database roles and first release (unperformed)

Terraform creates secret metadata only. Never add `aws_secretsmanager_secret_version`,
secret values in Terraform variables, GitHub variables, `NEXT_PUBLIC_*`, images
or release manifests. Populate these named secrets using restricted files and
Secrets Manager outside Terraform (CLI `--secret-string file://<restricted-path>`
does not put the value itself in argv). Do not print `get-secret-value` output.

| Secret suffix under `shrike-<environment>/` | Owner / content |
| --- | --- |
| `github-key` | Worker key-init only: GitHub App PEM, written 0600 in task volume |
| `github-webhook` | API: random HMAC secret, at least 32 characters, configured in App |
| `github-oauth` | API: App's user OAuth client secret |
| `dashboard-key` | API: persistent generated Fernet key (URL-safe base64 of 32 random bytes), as in the dashboard runbook |
| `database-api`, `database-worker`, `database-dispatcher`, `database-migration` | Populated by explicit bootstrap task as verify-full SQLAlchemy URLs |

RDS manages the master password in its own secret. Only the separate bootstrap
task role can read it and write the four application DB secrets. An approved
federated operator runs `shrike-<env>-bootstrap` once on the private app subnet
with the migration security group, public IP disabled, and an `app` container
environment override `SHRIKE_BOOTSTRAP_DATABASE=explicitly-approved`. Inspect
sanitized exit code/log status; default execution refuses. This creates separate
LOGIN roles, removes PUBLIC schema creation and grants migration DDL/runtime
DML/default privileges. It persists passwords before DDL and reuses them after a
crash. It refuses mismatched hosts, roles or insecure URL options. It is not a
password rotation tool; rotate deliberately with an operator procedure updating
DB role and secret together, then replace affected tasks. Runtime roles still
share table DML authority; application repository authorization remains the
tenant boundary, with no claim of database row-level tenant isolation.

Verify the RDS public CA fingerprint in `infra/tools/versions.json` against the
[AWS truststore](https://truststore.pki.rds.amazonaws.com/global/global-bundle.pem).
The committed CRT contains public certificates only. Runtime URLs require
`sslmode=verify-full` and `/etc/ssl/certs/shrike-rds.crt`. No master credential is
passed to regular services. Bootstrap/migrations do not seed or reset the AI
ledger, attempts or application data.

After approved apply, `terraform output -json deployment` supplies source-free
metadata. Save it privately, validate account/environment and upload to the assets
bucket at `config/deployment.json` with SSE-S3 using the federated operator.
Only the operator can update that object; the publisher cannot. Release manifests
are immutable. Keep API-origin HTTPS fixed and configure App webhook
`https://<api-host>/webhooks/github` and OAuth callback
`https://<web-host>/api/backend/auth/github/callback` according to the
[dashboard runbook](dashboard-local.md) and App permissions. Verify the actual
callback path/configuration before enabling the integration.

Dispatch **Deploy or roll back existing ECS services** with the manifest commit
and empty rollback key. It runs a single expand-only migration under a PostgreSQL
advisory transaction lock, waits for exit 0, then registers digest-pinned revisions
and rolls four services to desired count 1. It saves previous revisions/counts
before changes, verifies the requested PRIMARY revision completed (a healthy old
circuit-breaker revision does not count as success), and restores previous counts
on failure after updates. Migration failure leaves services unchanged. Failure to
restore is visible as `rollback_failed`; investigate rather than declaring success.
First deployment restores count 0 if it fails. A 45-minute workflow allows bounded
migration, rollout and rollback waits using a short-lived one-hour role session.

Changing task policy/roles/configuration needs Terraform review and release;
changing agent/Ruff/SSM versions needs Terraform review and scanner replacement
as well. App deployments alone do not update the remote scanner. Verify exactly
one online tagged scanner with the expected agent checksum, fixed numeric SSM
document version and mirrored image digest before accepting reviews.

## Live acceptance checklist (unperformed)

- Confirm HTTPS/DNS and ALB target health; API live/ready succeed, unauthenticated
  history is401, and an authenticated user cannot access a second user's
  unauthorized repository even by direct API URL. Verify Secure/HttpOnly/session
  cookie handling across the two hostnames and actual OAuth/logout/expiry.
- Verify database/cache have no public reachability, RDS rejects non-TLS and
  Redis rejects unverified certificates/password/default-user access. Demonstrate
  allow/deny IAM boundaries with the actual task roles. The local ACL test proves
  Celery command/key compatibility only, not ElastiCache IAM enforcement.
- Deliver a signed synthetic public test-repository PR and a duplicate delivery.
  Verify canonical head authorization, outbox dispatch, two-slot scanner execution,
  deadline/generation/changed-line validation, stored findings and dashboard
  display. Confirm no automatic GitHub comments or paid model calls. Live GitHub
  integration needs separate explicit authorization; use the existing publication
  runbook for independently opted-in write tests.
- [IAM Redis tokens](https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/auth-iam.html)
  expire after 15 minutes; credentials refresh on every new connection. AWS closes
  established IAM connections after 12 hours. Exercise both expiry/reconnect and
  rotated ECS role credentials, including a long-running consumer. Celery retries
  broker connections at most 3 times, then ECS restarts; PostgreSQL leases/outbox
  recover work. Actual managed reconnect behavior is not yet verified.
- Interrupt a running worker and replace the scanner/Redis node. Fargate stops
  after at most 120 seconds, shorter than a 180-second review. Demonstrate lease
  expiry, retained attempt counts, stale-result rejection and bounded recovery;
  do not assume every job drains. Existing local process-kill tests exercise
  recovery, not the Fargate signal path. One scanner has an intentional replacement
  outage; unavailable scanners yield a bounded deferred retry.
- Kill a scan, verify its Docker container expires, input/output deletion, 5-minute
  Lambda sweep and 1-day lifecycle backstop. Observe cleanup backlog/error alarms.
  S3 cleanup is best effort; hard deletion at the exact expiry time is not claimed.
- Restore a RDS backup into a separate isolated validation instance; check schema,
  tenant access, attempts and cumulative AI ledger without resetting accounting.
  Confirm deletion protection/final snapshot behavior. Do not destroy original data.
- Subscribe/confirm SNS, enable reviewed CloudWatch actions, activate the Billing
  tag, test synthetic error/latency/backlog/heartbeat/cleanup and $200/$250 budget
  notifications. Show actual CloudWatch dashboard/X-Ray evidence and measured
  cost. Alarm thresholds are initial operational choices, not measured SLOs.

## Observability and privacy

Automatic HTTP/SQL/SDK instrumentation is deliberately absent. Python API,
outbox, ingestion, review and scan events contain only allowlisted stage/outcome,
service/deployment and validated internal request UUID (spans only). No source,
prompts, URLs/query strings, repository paths, cookies, tokens, exception text or
external baggage enters these manual spans. HTTP logs omit paths; Nginx access/error logs and ALB access
logs are disabled because OAuth query strings can contain codes/state. Frontend
server spans cover the BFF only and never serialize request/response bodies.

Telemetry defaults off locally. Cloud sidecars receive loopback OTLP HTTP 4318,
limit memory/batches, sample 5% of spans and send content-free metrics every 30s.
Metrics use low-cardinality dimensions; request IDs never label metrics. Only
own log groups and regional X-Ray writes are permitted; X-Ray write APIs and
SSM metadata APIs require documented wildcard resources. Telemetry delivery may
drop during failures and is not the durable review/audit source. Log retention is
14 days; CloudWatch shows target errors/p95/CPU, DB memory/connections, queue age
and worker/dispatcher/scanner health. Broker reachability in the product status
page remains honestly unavailable until separately implemented; cloud telemetry
does not invent that dashboard value.

## Rollback and incident procedure (unperformed)

Retain workflow and S3 `releases/<release-commit>/rollback-<run-id>.json`. It
contains revision ARNs/counts and status, never secrets or code. In the protected
deployment workflow choose the same environment and failed release commit, and
provide that exact rollback key. Restoration validates account/environment and
all four task-family identities, waits for stable services and verifies the
previous revisions/counts. Keep previous ECR tags/task revisions for this reason.
If CI is unavailable, use the federated operator and the report-only-by-default
CLI `python -m shrike.deployment --config <metadata> --manifest <manifest>` to
validate metadata, then separately approve `--deploy --rollback <snapshot>` with
`SHRIKE_DEPLOY_APPROVED=true`. Never use a snapshot from another environment.

Database migrations are not automatically downgraded. Require backward-compatible
expand-only schema changes for rolling releases; destructive/contract changes
need a separate migration design and recovery approval. Review bootstrap/scan
agent compatibility before restoring older images. Do not reset attempts or AI
accounting to unblock a release. If rollback cannot stabilize, stop dispatch/new
ingestion through an approved maintenance change and investigate sanitized
task/alarm statuses; source, payloads and secret values must not enter reports.

## Teardown (unperformed and separately approved)

Scaling ECS to zero is not full teardown. Review the environment/account and data
retention decision first. Stop new deliveries, drain or deliberately interrupt
workers preserving leases, then scale the four services to zero. Record final
backup/restore evidence and accounting state. Disable alarm actions during the
approved maintenance window; keep cleanup until scanner artifacts have expired.

Review a Terraform destroy plan; **do not run it automatically**. RDS and secret
`prevent_destroy`, RDS/ALB deletion protection, nonempty/versioned buckets and
ECR images intentionally block blind destruction. A separately reviewed change
must remove those protections only for explicitly approved resources. Retain a
unique final RDS snapshot (skip_final_snapshot stays false), remote state/lock
history and any legally/operationally required secret recovery window. Delete
only this environment's expired scans, release object versions and ECR images
after retention/rollback approval. S3 scans policy requires its VPC endpoint, so
inspect/empty it from approved private compute before removing that endpoint.

Remove paid environment compute/network/data/telemetry in dependency order, then
verify no NAT/EIP/ALB/EC2/EBS/cache/database or residual charge remains. Retained
snapshots, state, ECR/S3 versions, secrets and KMS keys still cost money. Bootstrap
state/assets are separate and protected: remove only under explicit final-retention
approval; never destroy the state bucket while it stores the only state copy.
If a GitHub OIDC provider is shared, leave it for other environments. Disable
cloud workflows/roles after final approved teardown and record residual costs.
