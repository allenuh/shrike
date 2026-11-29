# ADR 0009: guarded hosted review in the automatic queue, and worker auto-publication

Status: accepted for implementation and mocked verification, 2026-11-27. No live request
has been made. Live use needs the operator steps in the
[live setup runbook](../runbooks/live-setup.md).

## Context

ADR 0004 restricted the automatic queue to the deterministic mock until a "separately
requested and verified queued-spending design" existed. The result was that Shrike's
automatic pipeline could not run a model at all. Posting comments also needed a manual
CLI call per report. The user asked for the product to work end to end: a pull request
gets an LLM-assisted advisory review comment without manual steps. This ADR is that
spending design.

## Decision

The queued worker may use the existing guarded OpenAI adapter only when **every** gate
passes. Otherwise the worker refuses at startup, before it claims any work.

| Gate | Enforcement |
| --- | --- |
| Separate queue opt-in | `AI_QUEUED_HOSTED_ENABLED=true`, in addition to `AI_PROVIDER=openai` and `LLM_LIVE_ENABLED=true` |
| Exact model allowlist | `LLM_OPENAI_MODEL` must appear in `LLM_MODEL_ALLOWLIST` |
| One request in flight per worker | `REVIEW_MAX_CONCURRENCY=1`. The ledger's `max_live` slot (1–2) also caps it across workers |
| Fresh verified pricing | `LLM_PRICING_PROFILE_PATH` from the official page, ≤24 h validity, token bound explicitly approved |
| Shared cumulative ledger | The engine reserves a conservative estimate in PostgreSQL before each attempt and enforces the hard stop and per-review cap |
| Private code | `LLM_ALLOW_PRIVATE_CODE=true` is still needed for private repositories |
| No construction in tests/CI | `CI`, `PYTEST_CURRENT_TEST` or `APP_ENV=test` refuse the real client |

**One attempt, never resent.** A paid call's identity is the analysis hash. Redelivery,
lease recovery, and a retry of the same revision all hit `paid_call_already_dispatched`
and finish with Ruff only (`static_only`). Provider failures are not retryable job errors.
The review completes with static findings and the failure reason.

**Settlement.**
- A 200 response with usage settles at reported tokens.
- An HTTP 401, 403 or 429 status line, read before any body, is a definitive unbilled
  rejection. It settles at zero, so one rate-limit response does not freeze the ledger.
- Timeouts, transport errors, missing usage and crashes keep the **full reservation**
  (`uncertain`/`dispatched`). That holds the only live slot until the operator checks
  provider usage and runs `budget-reconcile` with explicit token counts. Reconciliation
  never releases a reservation without counts and never unfreezes a budget.

**Auto-publication.** With `GITHUB_AUTO_PUBLISH_ENABLED=true`, the worker calls the
existing `publish_review` use case after a job reaches `completed`. This also requires
`GITHUB_MODE=live`, `GITHUB_PUBLISHING_ENABLED=true` and non-empty
`GITHUB_PUBLISH_REPOSITORY_GRANTS`. Publication keeps its own durable state (ADR 0005):
stale-head checks, idempotent markers, and uncertain writes kept instead of reposted. A
publication failure is logged and never changes the completed review. The CLI remains
the manual path.

## Tradeoffs

- Any uncertain call blocks hosted review (fail-closed) until it is reconciled manually.
  This is deliberate: no automatic billing reconciliation exists.
- The 401/403/429 zero-settlement relies on the provider not billing rejected requests.
  If that assumption is wrong, it understates spend by at most one reservation per
  rejection. Revisit it if provider billing documentation says otherwise.
- Publishing inline on the review task couples timing, not state. A slow GitHub write
  delays the next message on that worker. It can't corrupt the review.
- The live evaluation ceiling was 5 requests per session. On 2026-11-29 the user
  explicitly raised it to 32, the corpus size (`LIVE_EVAL_REQUEST_CEILING`, enforced by
  both the settings and the ledger), so the hosted model can be measured on the whole
  corpus. The cumulative warning/hard-stop thresholds and the per-review cap are unchanged.

## Affected documents and migration

No schema migration. The new environment flags default to off, so existing deployments
behave exactly as before. AGENTS.md, AI_COST_CONTROLS.md, the README, ROADMAP and
`.env.example` reference this ADR.
