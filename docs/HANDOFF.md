# Shrike project handoff

Start with the [README](../README.md), run the [seeded demo](DEMO.md), then inspect
the [architecture](ARCHITECTURE.md) and [tradeoffs](DECISIONS.md). For a 15-minute
code tour, follow a signed webhook through `shrike_api/webhooks.py`,
`adapters/persistence/ingestion.py`, `application/dispatch.py`,
`shrike_worker/runtime.py`, `application/review.py` and `application/publication.py`.
Compare `test_celery_pipeline.py` and `test_dashboard_auth.py` with those boundaries.

## Delivered and verified scope

- Python changed-file analysis using isolated Ruff, deterministic mock AI and
  evidence/changed-line validation, with explicit degraded/partial results.
- Durable authenticated ingestion, PostgreSQL outbox, Redis/Celery transport,
  fenced execution/attempts and tested duplicate/broker/process-loss recovery.
- Independent advisory publication, inline/summary fallback, external ID storage,
  stale-head and uncertain-write handling; GitHub network calls are mocked.
- Responsive Next.js dashboard with filtering/pagination, finding evidence,
  read-only demo, server-owned OAuth/session contracts and backend repository
  authorization. One live GitHub sign-in was performed on 2026-11-29: only the granted
  repository was listed, and sign-out held. The multi-account and
  access-revocation checks have not been performed.
- Repeatable quality/load/security/build checks, labeled fixtures and honest
  limitations. Optional Terraform/OIDC/container/telemetry configuration is locally
  validated, not deployed. [The audit](PORTFOLIO_AUDIT.md) records exact final checks.

## Outstanding work and risks

0. **Broaden the real-model evidence.** [ADR 0009](adr/0009-queued-hosted-review.md)
   added an opt-in hosted model in the queue, automatic comment publication, real-model
   evaluation and ledger status/reconcile commands. On 2026-11-29 the live GitHub path ran
   with the mock and with `gpt-6-luna`, and the 32-case corpus was measured once through
   the hosted path with prompts `review-v2` and `review-v3` (see "Live verification" in
   [ROADMAP.md](ROADMAP.md)). That is one model on a small corpus the project labeled
   itself, and `review-v3` names the same rule families the corpus tests. A
   representative holdout corpus and repeated runs are still needed. The per-session
   live evaluation ceiling is 32 requests, raised from 5 by explicit user decision on
   2026-11-29.
1. Separate admission waiting from execution attempts; extend independently labeled
   security/data-flow/reachability coverage and add a representative holdout corpus.
2. Implement/review retention and backup restore without losing publication
   tombstones or cumulative AI accounting. Session cleanup and secret rotation are
   not automated. Source evidence in private-repository reports needs lifecycle care.
3. Obtain separate authorization for live GitHub/OAuth/publication, real-model
   evaluation or any AWS spending. Verify actual IAM/TLS/SSM/Redis reconnect,
   Linux prefork/Fargate recovery, alarms and restore before production claims.

Do not enable hosted AI in automatic workers, reset budgets/attempts, execute
untrusted repository code, or treat the sample dashboard metrics as benchmark data.
The approved AWS profile has single-AZ/NAT/scanner failure domains and an estimated
$205–270/month low-traffic allowance; this is not a measured bill or spending cap.

Local startup/stop: [QUICKSTART.md](QUICKSTART.md). Cloud bootstrap, secrets,
migration, release/rollback and protected teardown: [AWS runbook](runbooks/aws-deployment.md).
Do not apply or destroy infrastructure automatically. All incomplete gates remain
visible in [ROADMAP.md](ROADMAP.md). The portfolio phase does not complete those gates.

## Three example resume bullets

These describe implemented capabilities and test evidence, not production adoption
or invented business impact. Keep the local/mock qualifiers when reusing them. The
hosted numbers come from `gpt-6-luna` runs on a 32-change synthetic corpus that the
project labeled itself. They show the pipeline works with a real model, not general
model accuracy. Quote the model-plus-Ruff result, which held under both prompts. The
model-alone 16/16 under `review-v3` is inflated by a prompt that lists the corpus's
rule families. The 87.5% figure is the deterministic mock baseline on the same
corpus. Don't list AWS as deployed experience.

- Built a Python/TypeScript pull request review platform with FastAPI, Next.js,
  PostgreSQL and Celery/Redis, using a transactional outbox and fenced leases to
  verify duplicate-delivery, broker-loss and process-loss recovery in local tests.
- Implemented GitHub App authorization, repository-scoped server sessions,
  evidence/changed-line validation and independent advisory publication with
  stale-head checks, idempotency and uncertain-write reconciliation, verified
  through mocked integrations and desktop/mobile browser tests.
- Built a reproducible 32-change labeled evaluation harness with a budget-guarded live
  mode. With an OpenAI model plus isolated Ruff, Shrike located all 16 planted defects
  with no false positives on 17 clean changes (strict rule+line precision 0.94,
  recall 1.00), for about a cent in total, against an 87.5% deterministic baseline.
  Fixed the silent-rejection and duplicate-finding issues the live runs exposed, and
  documented the corpus's synthetic, self-labeled limits.
