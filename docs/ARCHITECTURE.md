# Shrike architecture

Current implementation, 2026-11-08. The local application is tested with synthetic
GitHub/model transports and actual PostgreSQL/Redis/Celery/Ruff. AWS resources and
release workflows are configured and locally validated, not deployed. Historical
[ADRs](adr) describe the scope when each phase was accepted; this document describes
the current source. [ROADMAP.md](ROADMAP.md) records evidence and incomplete gates.

## Runtime and deployment mapping

```mermaid
flowchart TB
  GH[GitHub webhook] -->|HMAC| API[FastAPI]
  Browser --> Web[Next.js dashboard]
  Web -->|server proxy| API
  API -->|receipt + outbox| DB[(PostgreSQL)]
  DB --> Dispatch[Dispatcher / recovery]
  Dispatch --> Redis[(Redis)]
  Redis --> Worker[Celery worker]
  Worker -->|authorize exact revision| GitHub[GitHub App adapter]
  Worker --> Ruff[Isolated Ruff]
  Worker --> Mock[LLM port: deterministic mock]
  Worker -->|fenced results| DB
  DB --> Publisher[Explicit advisory publisher]
  Publisher -->|COMMENT only| GitHub
```

The standalone operator CLI can select the guarded hosted LLM adapter separately;
automatic Celery processing cannot. The default dashboard is a separate display
demo served by Next.js: it contacts neither FastAPI nor GitHub. Explicit live mode
uses the server proxy and API-owned OAuth session. Demo figures are not measurements.

| Locally verified process/service | Optional AWS configuration, not deployed                 |
| -------------------------------- | -------------------------------------------------------- |
| API, Next.js, worker, dispatcher | Four private ECS/Fargate services                        |
| PostgreSQL                       | Encrypted Single-AZ RDS PostgreSQL 17 with verified TLS  |
| Redis transport                  | Non-clustered TLS/IAM ElastiCache Redis OSS 7.1          |
| Host-orchestrated isolated Ruff  | Private EC2 scanner via bounded encrypted S3/SSM adapter |
| Opt-in manual OpenTelemetry      | Collector sidecars, CloudWatch/X-Ray, alarms             |

The [cloud diagram/runbook](runbooks/aws-deployment.md) covers ALB/ACM ingress,
private subnets, one NAT, secrets, OIDC releases, rollback and protected teardown.
EC2 preserves Docker isolation unavailable to this scanner on Fargate. The small
single-AZ/NAT/scanner profile intentionally has availability limits; no cloud cost,
latency, IAM enforcement or deployed recovery measurement is claimed.

## Source and interface boundaries

```text
apps/web/src/app/                Next.js pages and allowlisted server proxy
apps/web/src/components/         Responsive views and shared interactions
apps/web/src/lib/                Typed API/contracts, fixtures, preferences, OTel
apps/web/tests/ and e2e/         Vitest/component and Playwright tests
apps/web/scripts/               Credential-free synthetic screenshot capture
services/api/src/shrike_api/     HTTP routes, sessions, errors and composition
services/api/alembic/versions/   One migration history; current 0007_dashboard
services/worker/src/shrike_worker/ Celery, dispatcher, execution/operations entry points
packages/backend/src/shrike/
  domain/                       Identities, states, strict schemas
  application/                  Auth, review, diff selection, dispatch, publication
  ports/                        GitHub, LLM, analyzer, persistence, queue protocols
  adapters/                     SQLAlchemy, GitHub HTTP, mock/hosted LLM, Ruff/SSM
  review_cli.py                 Standalone reports and guarded hosted operations
  publication_cli.py            Independent report-only/opt-in publication
  evaluation.py                 Labeled exact-line evaluator
tests/                          Unit, database/queue/failure tests and inert fixtures
scripts/                        Verification, load, container and release tooling
infra/docker/                   Pinned images, hardened containers and TLS proxy
infra/scanner/                  Trusted host agent and bounded cleanup
infra/terraform/                Bootstrap, environment roots and shared modules
docs/                           Quickstart, demo, ADRs, evidence and runbooks
.github/workflows/              Credential-free checks and manual OIDC releases
```

One shared Python backend and database schema serve separate process entry points,
not network-separated business-logic microservices. FastAPI owns HTTP contracts,
not analyzer/provider implementation. SQLAlchemy, GitHub, AI and transport details
stay behind typed ports. Next.js consumes authorized API schemas, never SQL tables.
Python uses uv/`uv.lock`; the frontend uses exact npm pins/`package-lock.json`.
No Semgrep analyzer or rules directory is implemented.

## Durable webhook-to-review flow

1. FastAPI bounds the raw body, verifies HMAC before trusting the event and validates
   routing fields. It commits a deduplicated minimal receipt/outbox before 202
   acknowledgement; duplicate deliveries return 200. No GitHub/model/broker call
   occurs in that acknowledgement path. Raw bodies and credentials are not stored.
2. The independent dispatcher claims due rows with database locking, publishes
   versioned ID-only messages and marks them sent. Publish ambiguity or lost Redis
   data can cause redelivery. PostgreSQL, not broker acknowledgements, decides
   whether the work can run. Redis is not the durable source of review truth.
3. Ingestion workers reconcile canonical App/installation/repository/PR state.
   Revocation updates access generations; draft/closed/archived and cross-repository
   or missing-head fork PRs are non-reviewable. Canonical identity wins over event
   ordering. A unique pending job and review outbox are committed transactionally.
4. Execution claims capture repository concurrency, immutable base/head identity,
   access generation, a UUID lease fence and attempt history. Checkpoints renew
   current claims only. Expired owners, stale generations/heads and revoked access
   cannot commit current results. Default limits are two active jobs globally and
   one per repository, a 180-second logical attempt deadline and three attempts.
5. Workers fetch bounded immutable diffs/files through the GitHub port. Path,
   encoding, symlink/submodule/binary and diff checks select eligible changed
   Python files. Ruff runs without repository configs, imports or dependency
   execution. Local Docker receives source on stdin; it has no network/mounts/
   credentials and has explicit resource/time/output limits. Cloud SSM accepts
   only a UUID and validates input/result identity and expiry. Semgrep is absent.
6. Mock AI receives bounded context. Candidates must have valid schemas, changed
   head lines and matching evidence/confidence. Invalid model prose/paths/links
   are rejected. Provenance/deduplication and coverage are retained. Required
   scanner failure is not a clean review; degraded/partial AI coverage is explicit.
7. Report, normalized findings and terminal execution state persist through a
   fenced transaction. Analysis completion never publishes feedback. The
   dispatcher/recovery loop reschedules bounded attempts without Celery autoretry
   or resetting lifetime counters. Admission denial currently consumes attempts,
   a measured weakness discussed in [BENCHMARKS.md](BENCHMARKS.md).

Job states are exactly `pending`, `running`, `completed`, `failed`, `canceled`.
Retry wait is represented by scheduling fields, not an extra public state. Job
deduplication includes stored repository/PR/base/head/policy identity. The current
ingestion policy digest is versioned in code; policy changes require an explicit
identity-version decision. The engine's separate analysis/cache hash includes
request, limits, prompt/schema, provider/model and analyzer version.

## Independent publication and uncertainty

`publication_cli` defaults to report-only. Actual writes need process/CLI opt-ins,
paired repository grants and narrowly scoped GitHub App tokens. Only validated,
medium-or-higher correctness/security/reliability findings at confidence ≥ 0.85 are
eligible, with a total cap of ten. Complete added diff lines receive right-side
inline comments; invalid/deleted/context/ambiguous locations become summary text.
No raw source/evidence is included in outbound comment prose.

One publication record per job stores bounded payload/digest, preparation lease,
write intent and external review/comment IDs. A definite API rejection differs
from timeout/crash/5xx uncertainty. Once a write may have occurred, bounded read-only
reconciliation matches the authenticated bot/identity marker/commit; absence of a
match does not authorize a blind repost. Partial IDs can be filled without another
write. GitHub cannot atomically compare head and publish: rechecks surround the
single advisory `COMMENT`, and a detected late write is retained as stale with IDs.
See [ADR 0005](adr/0005-github-publication.md) and the [publication runbook](runbooks/github-publication.md).

## Authorization, persistence and privacy

The schema has 16 application tables plus Alembic metadata: installation/repository/
PR/job/finding/execution history, receipts/outbox/admission, reports/publications,
OAuth states/sessions and independent AI accounting. Composite ownership keys and
query predicates enforce installation/repository relationships. Migrations are
explicit, not startup side effects; destructive downgrade tests use ephemeral data.

Live OAuth uses S256 PKCE, short-lived browser-bound single-use state and opaque
HttpOnly session cookies. Tokens/PKCE material are encrypted server side. Sessions
expire within one hour or provider expiry; refresh tokens are discarded. Every
request checks current GitHub user/repository membership and active local access,
including lists, snippets and aggregates. Unknown/inaccessible resources share 404.
No frontend filter grants permission. Production forbids development bearer auth.

The standalone hosted adapter has fixed endpoints, explicit live/private-egress
opt-ins, verified expiring pricing/token bounds and conservative atomic PostgreSQL
spending reservations. Missing/uncertain accounting fails closed and survives
restarts. CI and tests use mocks. Queued hosted review is opt-in under ADR 0009
and verified only with mocked transports; no live call is evidence here.
[AI_COST_CONTROLS.md](AI_COST_CONTROLS.md) details the budget and operational limits.

Logs/manual OTel use allowlisted identifiers/stages/outcomes, not source, prompts,
URLs/query strings, repository paths, credentials or raw exceptions. Persisted
bounded finding evidence remains sensitive. Automatic review/receipt retention,
session storage cleanup and backup/restore automation are incomplete; proposed
retention periods are not deletion guarantees. [SECURITY.md](../SECURITY.md) covers
trust boundaries, credential handling and remaining risks.

## Product metrics and verification limits

Metrics aggregate authorized jobs in the selected creation window. Success/failure
denominators include completed+failed only; mean processing time uses completed
start/finish durations. Pending/running/canceled are excluded from rates. Dashboard
leases/outbox are ownership/work evidence, not global worker heartbeat or broker
reachability; those remain unavailable in the product page. Optional cloud metrics
are separate, with deployed export/alarms unverified.

[EVALUATION.md](EVALUATION.md), [PERFORMANCE.md](PERFORMANCE.md) and the
[portfolio audit](PORTFOLIO_AUDIT.md) record actual commands/results. Passing local
failure/authorization tests does not verify live GitHub/OAuth/models, Linux prefork
kill semantics, a production SLA or AWS behavior. [DECISIONS.md](DECISIONS.md) is the
short interview-oriented tradeoff guide; the roadmap keeps incomplete gates open.
