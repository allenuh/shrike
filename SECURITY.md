# Security and privacy

Shrike is a locally tested portfolio project, not a security certification or a
production service with a response SLA. Tests use synthetic public data and mocked
GitHub/model adapters. Live OAuth/App/publication, real-model quality and deployed
AWS enforcement remain unverified. See [the audit](docs/PORTFOLIO_AUDIT.md).

## Trust boundaries

- Webhooks are bounded and HMAC-verified against raw bytes before events are
  trusted. Delivery IDs and immutable base/head/policy identities deduplicate work.
- Every dashboard list, detail, snippet and aggregate enforces backend repository
  authorization. Production rejects development bearer auth. Live OAuth uses PKCE,
  single-use browser-bound state, opaque HttpOnly sessions and encrypted provider
  tokens. Current GitHub access is rechecked; an outage fails closed.
- Repository content, model responses and diff locations are untrusted data.
  The analyzer never executes/imports source, installs fetched dependencies, runs
  hooks/builds/tests or loads repository analyzer configuration. Models cannot call
  tools. Findings must pass schema, confidence, evidence and changed-line checks.
- Ruff runs in a pinned non-root, read-only, network-disabled container with no
  mounts/credentials and bounded CPU/memory/process/time/input/output. Trusted host
  Docker access remains powerful; this is not protection from host/kernel compromise.
  API/worker containers never receive the Docker socket. The optional EC2 runner
  uses UUID-only SSM commands and bounded expiring encrypted S3 objects.
- PostgreSQL leases/generations fence stale workers; retries retain attempt history.
  Publication requires separate opt-ins and scoped App permissions. Ambiguous
  writes are reconciled without blind reposting; detected late-head writes retain
  their external IDs as stale. No automatic approval, rejection, merge or code edit.

## Data and credentials

Keep PEMs, provider keys and real environment/state/plan files outside Git. The
placeholder `.env.example` is documentation, not an active settings file. Backend
settings do not auto-load `.env`; Compose commands select that template explicitly.
Frontend secrets stay server side: no `NEXT_PUBLIC_*` credential or browser bearer
token. Dependency installs concern trusted pinned Shrike tooling with npm lifecycle
scripts disabled, never an analyzed repository's dependencies.

Persisted findings/reports can contain bounded source evidence and are sensitive
when the input repository is private. Raw webhook bodies, full diffs, prompts and
raw model replies are not retained by the review pipeline. Reports exported by an
operator must stay in restricted storage. Logs/manual telemetry omit source,
prompts, credential values, cookies, query strings, repository paths and raw
dependency exceptions. Synthetic screenshot capture uses a fresh demo session,
blocks off-server browser requests and contains no real account/code.

The proposed 30-day review/7-day receipt content retention is **not automated**.
Operators must manage retention; preserve publication identity tombstones and the
cumulative AI ledger when designing erasure. Session-expiry checks do not implement
storage cleanup or automated secret rotation. Cloud scanner-object/container cleanup
is configured, but its deployed behavior has not been tested. Backups/restore and
private-data lifecycle remain operational gates, not completed guarantees.

## Paid AI and cloud

Default automatic analysis is mock-only. The queue can use the hosted adapter only
through the separate ADR 0009 opt-in, at concurrency 1 with one attempt. The adapter needs
separate live authorization, verified current pricing/token bounds, an allowlisted
model, private-code egress consent, a persistent reconciled ledger and finite request
allowance. Unknown/uncertain cost fails closed; retries do not silently buy new
requests. See [AI cost controls](docs/AI_COST_CONTROLS.md). No real model call was
made for portfolio evidence.

Terraform creates secret metadata, not secret values. AWS OIDC roles, networking,
TLS, logs and alarms are configured and locally tested; no resources were applied.
ALB target certificates encrypt traffic but are not identity-validated by ALB;
private security groups provide the origin boundary. The small topology is not
highly available. Budget alerts do not cap spending. Cloud operation needs separate
approval and the [live acceptance checklist](docs/runbooks/aws-deployment.md).

## Reporting a concern

Do not put credentials, private source or exploit details containing sensitive
data in public issues. Contact the repository owner through a private channel you
already trust before sharing sensitive material. No dedicated vulnerability inbox,
managed bounty program or guaranteed response time has been established.
