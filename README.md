# Shrike

**Advisory pull request review, with a traceable path from webhook to finding.**

Shrike helps Python maintainers inspect changes without giving an automated
reviewer permission to execute their code or decide whether to merge. It combines
isolated Ruff checks with a validated LLM interface, stores review history, and
offers a repository-scoped dashboard and an independently opted-in GitHub publisher.

**Status:** locally tested portfolio project. On 2026-11-29 it reviewed a real pull
request end to end on GitHub, first with the deterministic mock and then with a hosted
OpenAI model (`gpt-6-luna`) through the guarded, ledger-accounted queue path
([ADR 0009](docs/adr/0009-queued-hosted-review.md)). On one synthetic PR it posted all
four planted defects with no false positive, for $0.000256. That is a single smoke
test, not an accuracy measurement; see "Live verification" in the
[roadmap](docs/ROADMAP.md). Automatic analysis uses the mock by default. The [live setup runbook](docs/runbooks/live-setup.md) lists the remaining
operator steps. AWS infrastructure is configured and locally validated, **not deployed**.
Semgrep and automatic content retention are unimplemented; production availability is unverified.

Built with AI coding assistants (OpenAI Codex, Claude Code) working under the project
rules in [AGENTS.md](AGENTS.md).

![Shrike dashboard with clearly labeled synthetic demo data](docs/assets/dashboard-demo.png)

## Try the demo

Requires Node.js 22.12+ and npm; Node 26.3.0/npm 11.2.0 were tested. In PowerShell:

```powershell
git clone https://github.com/allenuh/shrike.git
cd shrike
npm ci --ignore-scripts --prefix apps/web
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:SHRIKE_WEB_MODE = 'demo'
npm run dev --prefix apps/web
```

Open [localhost:3000](http://127.0.0.1:3000). No accounts, database, keys or cloud
services are needed. The 18 reviews are invented display fixtures, not measured
analysis results. Follow the [three-minute walkthrough](docs/DEMO.md) or
[quickstart](docs/QUICKSTART.md) for POSIX commands, backend setup and mock pipeline tests.

## How it works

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
  Worker --> Mock[LLM port: mock default / opt-in guarded OpenAI]
  Worker -->|fenced results| DB
  DB --> Publisher[Advisory publisher: CLI or opt-in auto]
  Publisher -->|COMMENT only| GitHub
  AWS["Optional AWS configuration<br/>Fargate / RDS / ElastiCache / EC2 scanner<br/>Not deployed"] -. deployment mapping .-> API
```

PostgreSQL owns jobs, attempts, leases and publication identities; Redis transports
opaque identifiers. Workers reject stale heads and revoked access. The publisher
maps eligible findings to changed lines, falls back to the summary and preserves
uncertain writes for reconciliation. It never approves, rejects, merges or edits code.
The [architecture](docs/ARCHITECTURE.md) and [engineering decisions](docs/DECISIONS.md)
explain these boundaries, including the separately guarded standalone hosted adapter.

**Stack:** Python 3.12, FastAPI, Pydantic, SQLAlchemy/Alembic, PostgreSQL, Celery/Redis;
Next.js, React, TypeScript, Tailwind, SWR/Zod; pytest, Vitest, Playwright; optional
Terraform/ECS, Secrets Manager and OpenTelemetry. This is a modular backend with
separate process entry points, one database and typed integration ports.

## Measured evidence

| Local evidence            | Result and scope                                                                                                                           |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| Quality corpus            | 32 synthetic changes, 16 labels: 14 TP / 2 FP / 2 FN; precision and recall **0.875**, zero wrong-line predictions                          |
| Hosted model (live)       | Same corpus, `gpt-6-luna` + Ruff: **16/16** defect lines found, **0/17** clean changes flagged, strict rule+line P/R **0.94/1.00**; see [EVALUATION.md](docs/EVALUATION.md) |
| Queue capacity experiment | 10/10 tiny synthetic jobs completed at concurrency 2; recorded p95 **8.955 s** with real PostgreSQL/Redis/Celery/Ruff and mocked GitHub/AI |
| HTTP experiment           | 120 loopback mixed requests, concurrency 8, zero protocol mismatches; accepted-webhook p95 **62 ms**                                       |
| Latest verification       | Exact test/build counts, commands and current measurements in the [portfolio audit](docs/PORTFOLIO_AUDIT.md)                               |

Quality/performance values above are the final 2026-11-08 local portfolio run, not production capacity. Ten
15-byte jobs, accelerated admission settings and a short HTTP burst do not establish
an SLA. The default-rate burst exhausted one job's retry allowance. The mock misses
security/data-flow cases and flags unreachable divisions. See
[methodology and limitations](docs/BENCHMARKS.md); no real-model quality or cloud
performance has been measured.

![Illustrative seeded finding detail, not a real GitHub review](docs/assets/review-demo.png)

## Evaluate the implementation

After [provisioning the pinned tools and local images](docs/QUICKSTART.md):

```powershell
uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --frontend --benchmarks --output-dir .cache/my-new-checks
```

This runs backend/database/security/failure tests, labeled evaluation, frontend
checks/build, browser secret scanning, desktop/mobile E2E and bounded load tests.
Use a new output directory each time. Tests use disposable local services; they
do not use a persistent demo database or make paid model requests.

- [Security and privacy](SECURITY.md): authorization, untrusted input, secrets and remaining risks.
- [Deployment / rollback / teardown](docs/runbooks/aws-deployment.md): optional AWS setup; approval required before provisioning or spending.
- [Cost model](docs/AWS_COSTS.md): planning allowances, not a measured bill.
- [Project handoff and three resume bullets](docs/HANDOFF.md): verified capabilities, audit findings and next steps.
- [Roadmap](docs/ROADMAP.md): dated evidence and explicitly incomplete gates.

Source map: [`apps/web`](apps/web), [`services/api`](services/api),
[`services/worker`](services/worker), [`packages/backend/src/shrike`](packages/backend/src/shrike),
[`tests`](tests), [`infra/terraform`](infra/terraform), [`docs/adr`](docs/adr).
