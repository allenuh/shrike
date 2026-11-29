# Shrike implementation roadmap

Planning baseline: 2026-11-06. The user redefined Phase 2 as persistence/read APIs and Phase 3 as secure GitHub App integration/PR ingestion. [ADR 0001](adr/0001-persistence-phase-scope.md) and [ADR 0002](adr/0002-github-ingestion.md) record the scope changes. Implement only requested phases. The user's standing authorization in `AGENTS.md` permits commits after meaningful verified tasks and pushes after completed verified phases; this does not authorize starting future phases.

## Status and evidence rules

Use `not started`, `in progress`, `blocked`, or `verified`. A phase is `verified` only when its exit criteria have recorded evidence. Code written, tests proposed, and manual steps documented are not equivalent to verification. If part of a phase passes, record that evidence while leaving the phase incomplete. Record command/date/environment details in the task report or a committed validation note; never invent output.

| Phase | Outcome | Status |
| --- | --- | --- |
| 0 | Repository inspection and implementation plan | Verified: documentation and repository-hygiene checks passed |
| 1 | Reproducible monorepo and full local foundations | Not complete: only Python/API/database prerequisites supplied by Phase 2 |
| 2 | Persistence and core backend read APIs | Verified: 124 tests, migrations/constraints/API isolation, lint/types, and loopback HTTP smoke passed |
| 2B | Full Redis/Celery dispatch and recovery | Required local portions delivered and verified in Phase 5; deployed runner/retention remain future hardening |
| 3 | Secure GitHub App integration and PR ingestion | Verified: 185 tests, migrations/security/CLI checks, lint/types, configuration and documentation validation passed |
| 3B | Safe immutable snapshots and static analysis | Partly absorbed into Phase 4: restricted Ruff/snapshot parser; queue integration and Semgrep remain deferred |
| 4 | Standalone AI-assisted analysis, guarded provider, reports and cost ledger | Verified to offline/mocked scope: 267 tests, isolated Ruff, migrations, budget/cache/security checks, lint/types and evaluation passed |
| 5 | Asynchronous ingestion/review processing through Redis/Celery | Verified locally: real transport/storage/scanner, mocked GitHub/AI; fenced retries/concurrency/recovery and guarded operations pass |
| 6 | Independent GitHub advisory publication and recovery (formerly 5B) | Verified locally: 349 tests, 91% coverage, mocked GitHub publication and real PostgreSQL/Redis/Celery/Ruff; evidence below |
| 7 | Authenticated Shrike dashboard (formerly 6B) | Verified locally: 378 backend tests, 10 frontend unit/component tests, 8 desktop/mobile E2E tests, frontend checks and production build; one live sign-in recorded under "Live verification" |
| 7B | Local MVP hardening and portfolio evidence | Testing/failure/load covered locally; portfolio deliverables verified below. Retention, backup/restore and deployed gates remain incomplete |
| 8 | Production-readiness testing and measurable system evaluation | Verified locally: 385 backend tests plus 2 runner tests, 10 frontend tests, 8 E2E, labeled metrics, API/queue load evidence; limitations below |
| 8B | Live model evaluation and operational accounting hardening | Separate follow-up; guarded adapter/ledger brought forward into Phase 4 |
| 9 | Optional private AWS deployment and OpenTelemetry | In progress: configuration/local validation implemented; no provisioning, apply or deployed acceptance evidence |
| Final | Portfolio readiness and project handoff | Verified to local scope, 2026-11-08: professional docs/demo/screenshots, audit fixes, 427 backend / 15 frontend / 8 browser tests, builds and repeatable measurements |
| ADR 0009 | Opt-in hosted model in the queue, worker auto-publication, hosted evaluation | Implemented and verified with mocked transports, 2026-11-27: 449 backend tests, 89% coverage. Live GitHub runs succeeded 2026-11-29 with mock AI and with `gpt-6-luna` (see "Live verification"). **Live evaluation and dashboard OAuth unperformed** |

Phase 2 supplies backend prerequisites; Phase 3 adds the inbox; Phase 4 adds standalone analysis; Phase 5 connects asynchronous processing. The user-requested Phase 6 publication supersedes 5B under [ADR 0005](adr/0005-github-publication.md); dashboard work initially became 6B. [ADR 0006](adr/0006-saas-dashboard.md) moves the user-requested dashboard into Phase 7 and defers hardening to 7B. Remaining local foundations, optional Semgrep/deployed-runner validation and hardening remain separately requested work. The user-requested Phase 8 evaluation is rebaselined under ADR 0007; hosted operations (8B) and cloud (9) remain separate follow-ups. Cloud does not require a paid model. Historical phase records retain their original validation snapshots.

## Project identity and AI budget update

This section records the earlier documentation-only planning update. ADR 0003 and the Phase 4 implementation below subsequently bring its provider/accounting gates forward; historical validation counts are not current source counts.

Shrike is the canonical name and `https://github.com/allenuh/shrike.git` is the canonical repository. The 2026-11-06 naming audit found the existing application/configuration already uses Shrike; no package, service, schema, or data rename is needed. Planned portfolio deliverables and future services must use Shrike.

The approximate total OpenAI API development budget is $10 USD, with cumulative warning at $7.50 and hard stop at $9.00. [AI_COST_CONTROLS.md](AI_COST_CONTROLS.md) is the planned enforcement contract. Phase 4 supplies a deterministic mock and provider contracts; Phase 8 supplies the verified pricing, persistent ledger, atomic reservation gate, and opt-in hosted/evaluation adapters. All ordinary development, CI/CD, unit/integration tests, and automated evaluation remain mock-only. No real AI API call or cloud action is authorized by this update. Existing phase order/status remains unchanged; the new controls are future acceptance gates, not completed features.

Validation record for this documentation/configuration task (2026-11-06, Windows/PowerShell):

- An inline Python standard-library validator run through `.venv/Scripts/python.exe -` passed: all 79 tracked/new project files have no stale project names or private-key blocks; ten Markdown documents have balanced fences and 34 resolving local links; all 60 example settings are unique placeholders with consistent mock/limit/budget values. The validator also checked final newlines, whitespace, conflict markers, canonical origin, secret/cache ignore rules, the exact seven-file change scope, and preservation of every pre-existing `AGENTS.md` instruction. The existing `.env` was not read or edited.
- `docker compose --env-file .env.example config --quiet` passed with a generated password supplied only to the child process. No services, tunnel, model requests, or cloud resources were started. Official model/pricing documentation was read; no authenticated OpenAI API call was made and no token rates were added as runtime defaults.
- `git -c core.excludesFile= diff --check` passed; Git emitted only LF/CRLF conversion notices. Application lint/type/test/migration checks were not rerun because no source, dependency, schema, or application behavior changed. Existing Phase 2/3 test records remain historical evidence; Phases 4/8 and all cost-control enforcement remain unimplemented.

## Phase 0: inspect and plan

Deliver exactly the requested planning/configuration files, with no application scaffolding or external API calls.

Acceptance criteria:

- Inspect tracked/untracked repository state and applicable contributor guidance without exposing existing secrets.
- Present the design and significant decisions before writing files.
- Create `AGENTS.md`, `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `README.md`, `.gitignore`, and placeholder-only `.env.example`.
- Cover requirements/non-goals, proposed structure, architecture/lifecycle, schema, decisions/tradeoffs, security/threats, phases, local tooling, risks/costs/scope creep.
- Check relative documentation links, placeholder-only environment values, ignore rules, diff whitespace, and absence of application scaffolding.
- Preserve the local `.env`; report validation performed and all unperformed application/integration checks honestly.

Validation record (2026-11-06, Windows/PowerShell, Python 3.12 interpreter):

- Repository inspection and pre-write design presentation completed; all seven requested files exist. The existing `.env` was neither read nor edited.
- An inline Python documentation/hygiene validator passed: eight relative Markdown links resolve, all 36 environment settings have unique names and placeholder-only values, 13 Git ignore cases behave correctly (including example files and lockfiles), and all seven files pass final-newline/trailing-whitespace/conflict-marker checks. Markdown code fences are balanced. Workspace inventory contains only these seven files plus the pre-existing `.env`, excluding Git internals.
- `git -c core.excludesFile= diff --check` passed (exit 0); Git emitted only its LF-to-CRLF working-copy conversion notice. Untracked files were covered by the explicit Python whitespace checks. `git -c core.excludesFile= status --short` confirmed the expected changes. The per-command override bypasses an unreadable global ignore configuration without changing repository/user settings.
- A manual consistency review confirmed requirements, lifecycle/schema, security, phase boundaries, limits, and deferred work agree across documents.
- No application tests/builds, Docker startup, migrations, real GitHub/LLM calls, tool-version compatibility checks, or cloud actions were performed. All implementation phases remain not started.

## Phase 1: local foundations

Create only the minimal monorepo foundation: shared backend package, FastAPI health routes, worker entry point, dispatcher command, Next.js shell, PostgreSQL/Redis Compose services, configuration validation, initial migration tooling, and CI. Do not implement webhook/review features yet.

Acceptance criteria:

- Pin supported Python/Node/container/dependency versions and commit package lockfiles. Document package-manager and environment-key format decisions.
- A fresh checkout starts using documented Compose commands; web/API health respond; database and broker remain on private networks; required migration/schema readiness is checked.
- Migrate an empty ephemeral PostgreSQL database to head; verify schema state. Document migration rollback/recovery policy, including any deliberately irreversible future migrations.
- Mock mode starts without GitHub/provider credentials; required placeholders fail startup with safe messages. No credentials appear in frontend bundles or config logs.
- Keep AI configuration mock-only in development/CI profiles; missing keys never trigger credential discovery or paid fallback. Label future example settings until implemented.
- CI runs Python lint/format/type checks, meaningful foundation tests, TypeScript/lint/build checks, and Compose configuration validation using synthetic local configuration.
- Record exact setup/check commands, tool versions, service health, and remaining manual prerequisites. Do not claim a live GitHub integration.

## Phase 2: persistence and core backend APIs

Current authorized scope: six SQLAlchemy models, initial Alembic migration, connection/session management, scoped repositories/history/detail/findings reads, filtering/keyset pagination/sorting, Pydantic schemas, a guarded synthetic development seed, safe errors/logging, and disposable PostgreSQL unit/integration verification. Do not add live GitHub webhooks, AI calls, frontend product features, or automatic commits.

Acceptance criteria:

- Use unique stable GitHub IDs for installations, repositories, and PRs; enforce PR number uniqueness within a repository, analysis identity uniqueness across base/head/policy, finding fingerprint uniqueness per job, and execution attempt uniqueness per job.
- Enforce explicit `pending`, `running`, `completed`, `failed`, and `canceled` job states, valid timestamps, bounded findings, valid line/path values, and nonnegative execution usage. Represent cancellation without pretending a worker/cancel endpoint exists.
- Enforce job installation/repository/PR ownership using composite foreign keys. Keep framework-independent read contracts separate from SQLAlchemy and HTTP implementations.
- Provide connection pooling and request-owned sessions with cleanup/rollback. No automatic migration or seed on API startup.
- Expose authorized repositories, review history, detail including findings/executions, and paginated findings. Support documented filters, allowlisted sorts, bounded limits, cursor validation, and deterministic tie-breakers.
- Deny protected reads by default. Development-only bearer access uses explicit server-side installation/repository grant pairs and active-status checks; production cannot enable it. Inaccessible objects return generic `404`; lists and filters cannot expand access.
- Use explicit Pydantic response allowlists that omit credentials and internal worker/policy/fingerprint columns. Structured logs and error envelopes never echo headers, raw exceptions, database values, private paths, or query input.
- Provide an explicit, idempotent synthetic seed CLI guarded by environment, loopback host, database name, and confirmation flag. Do not expose a seed endpoint or mutate unrelated data.
- Verify real PostgreSQL migration up/down/up and metadata agreement, uniqueness/check/FK behavior, scoped API responses, pagination, revocation, secret redaction, seed repeat/refusal, rollback, and database-per-test isolation. Unit tests must run without Docker; full integration tests must use disposable PostgreSQL, not SQLite.
- Pass locked dependency checks, Ruff lint/format, strict mypy, Compose validation, and relevant tests. Document manual setup/migration/API commands and distinguish them from actually executed checks.

Verification record (2026-11-06; Windows/PowerShell, Python 3.12.6, uv 0.13.7, Docker Server 29.9.2, digest-pinned PostgreSQL 17):

- `uv --cache-dir .cache/uv run --locked python scripts/test_backend.py -q --cov=shrike --cov=shrike_api --cov-report=term-missing`: **124 passed in 14.61 seconds; 98% statement coverage** across shared/backend API modules. This includes real PostgreSQL upgrade/down/upgrade and Alembic metadata checks, uniqueness/FK/check violations, base-revision identity, seed repeat/refusal, per-test database isolation, rollback, scoped reads, stable pagination, paired/empty grants, revocation, safe responses, and redaction. Temporary test containers were removed by the runner; an explicit Docker inventory check confirmed no `shrike-tests-*` containers remained.
- Unit-only execution without Docker: **38 passed** using `uv --cache-dir .cache/uv run --locked --offline pytest tests/unit -q -p no:cacheprovider --basetemp <unique-workspace-cache-directory>`. The ordinary sandboxed unit command initially hit permissions on pytest cache/temp directories created by an elevated run; the successful rerun used a fresh workspace temp directory and disabled that shared cache. No application change was needed for this environment restriction.
- `uv --cache-dir .cache/uv run --locked --offline ruff check .`: passed. `uv --cache-dir .cache/uv run --locked --offline ruff format --check .`: 42 files already formatted. `uv --cache-dir .cache/uv run --locked --offline mypy`: passed for 35 source files, including migrations and tests. Initial formatting/type issues were corrected before these successful checks.
- `uv --cache-dir .cache/uv lock --check --offline`: passed; 44 locked packages. Direct imports are explicitly pinned; editable package rebuilds succeeded. Initial dependency installation needed approved registry access because the sandbox blocks network access; the runtime tests used no external GitHub/LLM services. The pinned Starlette test client required `httpx2`; its deprecated `httpx` fallback was replaced before the successful suite.
- `docker compose --env-file .env.example config --quiet` with a generated exported local password: passed. This validates the database-only Compose configuration without reading the existing `.env`; the persistent Compose demo stack was not started.
- A temporary loopback Uvicorn process against a separate synthetic `shrike_demo` database passed real HTTP liveness/readiness, authorized repository/history/detail/findings reads, request IDs, and anonymous `401` checks. Programmatic Alembic upgrade/head consistency and the guarded seed CLI (insert, then no-op) passed. The token was generated in memory; captured server output contained neither token nor request URL paths. The API process and task-owned temporary migration/demo database container were stopped/removed afterward.
- Documentation/source hygiene checks passed for seven Markdown documents, 16 relative links, 40 placeholder-only environment values, synchronized PostgreSQL image pins, exact dependency pins, and all 53 tracked/new source/document files. Existing `AGENTS.md` is unchanged. `git -c core.excludesFile= diff --check` passed with only Git's LF/CRLF conversion notices. The pre-existing `.env` was neither read nor edited and remains ignored.

Manual steps still required: follow [backend-local.md](runbooks/backend-local.md) to create/reuse your persistent local demo database/password, export a generated development token and grants, migrate/seed, and start the API. The persistent Compose recipe is documented, not claimed as performed. Phase 2 was subsequently committed and pushed as `9fc377e` before Phase 3. Real user login, full Phase 1 services/CI, broker dispatch, AI/static execution, frontend, retention automation, and cloud remain deferred.

## Phase 2B: webhook durability and job orchestration (deferred)

Implement signature verification, supported-event validation, receipt/outbox persistence, canonical reconciliation through a fake GitHub adapter, Celery dispatch, run identities, leases, retries, and broker-loss recovery. Real adapter connectivity is deferred to Phase 5.

Acceptance criteria:

- Missing/wrong signatures, malformed payloads, and oversize/chunked bodies return documented errors without scheduling work. Valid signatures are tested over exact bytes.
- Replaying the same event 100 times creates one delivery receipt and one intended review run; different deliveries for the same base/head/policy still create one run.
- Kill dispatch after publish but before marking; duplicate work is harmless. Stop Redis during ingestion; accepted events remain in PostgreSQL and dispatch after recovery.
- Simulate Redis data loss and a worker crash after claim; reconciliation recovers work, fences old owners, and records attempts. No stale attempt can overwrite a newer result.
- Synthetic draft/close/base-change/removal/reordered lifecycle events yield correct skip/cancel/supersede state. A stale installation event cannot restore access.
- Demonstrate p95 acknowledgement under 500 ms for 100 sequential events on a documented local machine. Record actual results even if the target is missed.

## Phase 3: secure GitHub App integration and PR ingestion

Authorized scope: read-only App authentication/client; signed webhook acceptance; canonical installation/repository/PR metadata; durable deduplication and job creation; bounded file/diff/commit/blob reads; mocked tests; and separate manual App/tunnel instructions. No LLM, analyzer execution, publishing, frontend, or real account/repository modifications are part of the implementation. Git source commits/pushes follow the separately authorized development policy.

Acceptance criteria:

- Verify current GitHub permission documentation and request Metadata, Contents, and Pull requests read only. Keep tokens short-lived, scoped and in memory; keep private keys outside the checkout and secrets out of logs/responses.
- Verify exact bounded raw bytes with HMAC-SHA256/constant-time comparison before parsing. Enforce header/schema/App/installation/repository/PR/SHA consistency, JSON encoding/content-type, and body limits even without Content-Length.
- Receive opened/reopened/synchronize plus relevant lifecycle actions. Persist minimal receipts and metadata; deduplicate delivery IDs and logical job identity. Create pending jobs only after canonical verification, cancel obsolete work, and quarantine fork/draft/closed/archived PRs appropriately.
- Disable/quarantine revoked installation/repository access immediately. Fence stale workers and serialize per-installation snapshots; preserve deleted tombstones. Handle inaccessible resources without leaking provider response bodies or rewriting ownership history.
- Keep every GitHub call behind a typed port. Bound JSON, pagination, file count, diff and blob bytes; reject external URLs/redirects/unsafe paths; verify immutable identities; refresh expired tokens and honor durable rate-limit/transient retry schedules.
- Test the API, client, worker CLI, migration up/down/up and data preservation, deduplication, stale leases/revocation races, scopes/identity errors, forks, invalid signatures, chunked oversize input, HTTP retry behavior, and log/response privacy using synthetic data and disposable PostgreSQL. No real GitHub API call is required.
- Pass lint, formatting, strict types, locked dependency and Compose checks. Document account actions separately and distinguish mocked verification from a future operator-performed live smoke test. Commit verified tasks and push only once this phase is verified complete.

Verification record (2026-11-06, Windows/PowerShell, Python 3.12.6, uv 0.13.7, disposable digest-pinned PostgreSQL 17):

- `uv --cache-dir .cache/uv run --locked --offline python scripts/test_backend.py -q --cov=shrike --cov=shrike_api --cov=shrike_worker --cov-report=term-missing`: **185 passed in 22.87 seconds; 93% statement coverage**. This includes the old read API, initial and ingestion migrations up/down/up, retention of Phase 2 data when downgrading ingestion, real constraint behavior, signed/chunked requests, canonical identity checks, duplicate deliveries/jobs, fork exclusion, revocation races, per-installation snapshot serialization, expired leases, retry exhaustion, JWT/read-only token scope/cache/refresh, pagination/redirect bounds, diff/blob limits, and the worker CLI with a fake GitHub adapter.
- Unit-only execution without Docker: **68 passed in 1.18 seconds**, using `uv --cache-dir .cache/uv run --locked --offline pytest tests/unit -q -p no:cacheprovider --basetemp <unique-workspace-cache-directory>`. The isolated workspace temp/cache approach avoids the previously documented sandbox cache permissions issue.
- Ruff lint passed; `ruff format --check .` reported 62 files already formatted; strict mypy passed for 54 files including worker, migrations and tests; `uv lock --check --offline` resolved the locked 49 packages. Commands used `uv --cache-dir .cache/uv run --locked --offline`. Initial schema regex compatibility, formatting and typing issues were corrected before the successful final checks. Worker coverage is included in the final run.
- `docker compose --env-file .env.example config --quiet` passed with a generated exported password; the isolated `shrike-github` configuration also passed with port 55433. No persistent demo stack or tunnel was started. The task-owned temporary migration container was inspected and removed; test-runner container inventory was empty after completion.
- Final documentation/source hygiene passed: 78 tracked/new source/document files, nine Markdown documents, 24 relative links, 42 placeholder-only example settings, valid synthetic JSON fixtures, and no credential-bearing dependency URLs, committed private-key blocks, local `.env`, caches, or generated artifacts. `git diff --check` passed with only Git's LF/CRLF notices. The existing `.env` was not read or edited.
- Current GitHub permission/JWT/token/webhook/retry documentation was checked, and the separate manual runbook links the official sources. The standing automatic-commit/phase-push policy is recorded in `AGENTS.md` and committed as `5ca78d6`. The feature commit and completed-phase push are authorized after validation; Git history and the task report record their actual outcomes.

Manual account steps are in [github-app-manual.md](runbooks/github-app-manual.md). App registration, private-key creation, installation, tunnel startup, live PR creation, and real GitHub smoke testing remain **unperformed**. The full feature is not production hosting/authentication: user OAuth, Redis/Celery transport, retention automation, and analyzer/publishing runtimes remain deferred. Forks and reinstallation/transfer with existing history are quarantined by design.

## Phase 3B: safe snapshots and static analysis (deferred)

First prove the sandbox, then implement bounded GitHub snapshot contracts, diff mapping, Ruff, and Semgrep. Use fake GitHub responses and actual pinned scanner tools in tests. No repository execution or live private code is permitted.

Acceptance criteria:

- A sandbox probe demonstrates no network, no service credential/host filesystem access, non-root execution, and enforced resource/time/output limits in the supported Linux worker container. No privileged container or Docker socket is used. If infeasible, mark the phase blocked and document a justified alternative before proceeding.
- Positive Ruff/Semgrep fixtures trigger expected rules; negative/clean fixtures do not. Repository analyzer configs and malicious hooks are ignored and never executed.
- Correctly handle fork SHAs, base changes, renames, deletions, duplicate paths, traversal, symlink/submodule/binary entries, missing patches, pagination, and truncation using synthetic fixtures.
- Enforce every PRD byte/file/line limit. Show explicit partial/skip reasons; incomplete input never produces a clean result.
- Map new-side findings to exact changed lines. Unchanged-line findings cannot become inline comments.
- Kill a scanner and worker; verify safe failure state, lease recovery, temporary-source cleanup, and janitor removal of crash leftovers. Analyzer failure cannot be recorded as zero issues.

## Phase 4: mock-assisted review and result persistence

The user's expanded Phase 4 request supersedes the original mock-only scope under [ADR 0003](adr/0003-analysis-engine-scope.md). Implement a queue/HTTP-independent snapshot engine, strict diff/file/context selection, required isolated Ruff (optional Semgrep deferred), deterministic mock and guarded OpenAI adapter, versioned prompts, normalized validated findings, reports/cache, persistent budget reservations, dry-run and evaluation commands. No real API calls, publishing, dashboard, queue wiring, or cloud work is authorized. Fenced job-state integration remains Phase 2B work; report persistence is verified independently.

Acceptance criteria:

- Parse bounded unified diffs and verify actual head-file line evidence. Reject incomplete/duplicate/unsafe/mismatched input; disclose unsupported/deleted/oversized/excluded files. Changed Python content is parsed as data and never imported/executed.
- Run digest-pinned Ruff in a non-root read-only networkless container without mounts, repository configs, inline policy suppression, credentials, Docker socket, or privileged execution. Bound CPU/memory/process/time/output and clean exact task-owned containers. Probe isolation and force scanner timeout; failure is never a clean review. Document host-operated runner limits before future worker integration.
- Keep `AI_PROVIDER=mock` as default, legacy alias lower priority, and all ordinary development/CI/tests offline. Unknown providers fail safely. Real adapter contracts use fake HTTP transports only and one structured model request, no tools, no automatic retries/fallback.
- Bound full serialized input/output token estimates, relevant changed-code windows, total context/diff/files/lines, and concurrency. Version prompts/model/analyzer/schema/policy. No supplied text can select tools or change application policy.
- Independently validate Pydantic output, real selected paths/changed lines/exact evidence, severity/confidence, message size/text, and supported security evidence. Reject invented or unsupported claims. Deduplicate known rule/path/line identities with retained provenance, deterministic ordering and capped findings. Optional model failures yield disclosed static-only reports.
- Report findings, summaries, coverage, model/prompt/analyzer metadata, content hash, latency, estimated tokens/cost, nullable actual usage/calculated cost, and cache hits. Authorize every cache access; include repository/installation/SHAs/content/model/prompt/policy in hash and check current access generation. Report persistence is transactional and replay-safe; raw prompts/diffs/model responses are not stored.
- Persist a shared reconciled spending ledger with integer micro-USD, $7.50 warning/$9.00 hard stop, per-review cap, global live slots and unique dispatch identities. Reserve before sending, keep uncertain charges/slots across restart, record available usage even for invalid findings, freeze on overruns, and prevent duplicate dispatch/settlement or retention resets. Test threshold races, budget denial with zero transport calls, migration up/down/up and prior-data preservation.
- Verify current official model/pricing docs and store a dated expiring example profile without implicitly enabling real calls. Missing/stale pricing, missing explicit bounded token-policy approval, missing credentials/opt-ins/access, unavailable ledger, and insufficient allowance fail safely. Dry-run sends no request or monetary reservation. Token upper bounds are disclosed as estimates, not exact tokenizer counts.
- Provide ten known-bug and ten clean synthetic cases, a runnable mock evaluation command, optional explicitly capped/session-bound live evaluation commands, and log/error privacy tests. No real live evaluation is required or claimed; mock results test orchestration only.

Verification record (2026-11-06 client date, Windows/PowerShell, Python 3.12.6, uv 0.13.7; UTC pricing verification falls on 2026-11-07):

- `uv --cache-dir .cache/uv run --locked --offline python scripts/test_backend.py -q --cov=shrike --cov=shrike_api --cov=shrike_worker --cov-report=term-missing`: **267 passed in 32.24 seconds, 91% statement coverage** after the final partial-usage accounting refinement. Includes all prior API/GitHub tests, real PostgreSQL upgrade/down/upgrade and Alembic metadata agreement, Phase 2/3 data preservation, scoped cache/revocation and retention independence, pricing/opt-in/credential/usage failures, parallel budget reservations and hard-stop equality, persistent uncertainty/slots/evaluation caps, duplicate settlement/dispatch, partial reported usage, overrun freeze, unavailable ledger, mocked Responses HTTP/timeout/rate-limit behavior, scanner policy/noqa/timeout, CLI privacy/dry-run, and malformed diff/model evidence checks.
- `uv --cache-dir .cache/uv run --locked --offline pytest tests/unit -q -p no:cacheprovider --basetemp .cache/phase4-unit-final-04`: **132 passed in 1.30 seconds**, without Docker. Earlier evaluation expected F823 for one unbound-name fixture; direct Ruff 0.17.4 verification established F821 and the fixture was corrected. One new outage test initially omitted budget initialization and exercised the unreconciled-budget guard instead; its setup was corrected before the final passing suite. Initial lint/format issues were corrected.
- `uv --cache-dir .cache/uv run --locked --offline ruff check .`: passed; `ruff format --check .`: **87 files already formatted**; strict `mypy`: **75 files passed**; `uv --cache-dir .cache/uv lock --check --offline`: **49 locked packages**. No dependency changes were required. Domain/application import checks prohibit HTTP/queue/SQL/provider-adapter dependencies.
- `uv --cache-dir .cache/uv run --locked --offline python -m shrike.review_cli evaluate`: **20 cases, 10 hits, 0 misses, 0 false-positive cases; 9 static hits and 1 deterministic mock hit**. Actual digest-pinned Ruff ran; no provider request was made. A synthetic snapshot produced one valid mock finding at changed line 1. Mock dry-run reported zero model cost; hosted dry-run, without key/database/live opt-in, estimated **6,345 input-token upper bound and $0.001635 reserved-cost ceiling** from the dated profile without sending a request or reserving money. The explicit ignored synthetic report artifact was inspected.
- Restricted Ruff 0.17.4 version/execution and trusted BusyBox isolation probe passed: UID 65534, no host mounts/secrets paths, read-only filesystem, blocked network, 128 MiB memory and 32-process cgroup limits. CPU/output/time bounds are set by the runner; forced scanner timeout/cleanup passed. Only trusted digest-pinned images were downloaded; no repository dependencies/configs/hooks/code were executed. Host Docker access is not a deployed worker architecture.
- Documentation/source hygiene passed for **107 tracked/new files, 12 Markdown documents, 46 resolving local links, and 58 unique placeholder settings**; JSON fixtures/profile parse, Ruff image pin agreement, preserved original AGENTS instructions, no stale project names/private-key blocks, safe ignore rules, and clean whitespace/conflict-marker checks. `docker compose --env-file .env.example config --quiet` passed with a child-process-only generated password. `git -c core.excludesFile= diff --check` passed with only LF/CRLF notices. The existing `.env` was never read or edited. Final Docker inventory contained no task-owned test/scanner/probe containers.

Remaining manual/deferred steps: [analysis-local.md](runbooks/analysis-local.md) documents offline commands and separately opted-in live setup/evaluation. No real OpenAI request, real model quality/encoding compatibility, billing reconciliation, account balance, or invoice ceiling is verified. The shipped price profile leaves bounded-token approval false. Semgrep, deployed runner/queue leases and 180-second queued attempt deadlines, billing recovery/audit workflows, retention automation, publishing, dashboard, and cloud remain deferred. The feature commit/push are authorized after final staged review; Git history and the task report record their actual results.

## Phase 5: asynchronous pull request processing

The user's current request supersedes the earlier publication scope. [ADR 0004](adr/0004-asynchronous-processing.md) brings the necessary Phase 2B outbox/broker/job lifecycle work into Phase 5. Do not implement publication, a dashboard, new infrastructure services, or real external integration calls. Use PostgreSQL as the durable authority, Redis/Celery as ID-only transport, existing isolated analysis, bounded/fenced retries, repository concurrency, provider admission, safe correlation logs and guarded development operations.

Milestone 1 verified (2026-11-06 client date): migration `0004_outbox` adds/backfills ID-only dispatch records. Webhook receipt acceptance and canonical review-job creation enqueue transactionally; broker calls never occur in the webhook handler. Dispatcher leases and scheduling survive publish failure, lost confirmation and lost broker messages; generations fence old confirmations. Scoped ingestion claims process only the addressed receipt. `uv --cache-dir .cache/uv run --locked --offline python scripts/test_backend.py -q`: **272 passed in 25.63 seconds**; Ruff lint passed, formatting checked **94 files**, strict mypy passed **81 files**. Migration up/down/up and metadata agreement passed. The phase remains incomplete pending the real Celery/Redis worker, fenced execution, operations and end-to-end failure verification.

Milestone 1 was committed as `6a567e4` (`feat(worker): add transactional ingestion and review outbox`). The later verification below completes the current asynchronous scope, not Phase 5B publishing.

Acceptance criteria for the completed local Phase 5 scope:

- Atomic receipt/job/outbox commits; no broker or review call in webhook acknowledgement. Versioned JSON ID-only messages; authenticated Redis; safe redelivery after ambiguous publish or broker loss. No result backend, remote control, pickle or task autoretry.
- Canonical access/identity/revision validation before gathering immutable bounded content and after analysis. Persist job states, attempts, first/current start/finish, due time, safe errors, result/findings and usage provenance under expiring fences. Duplicate messages/restarts cannot duplicate rows or let old workers overwrite results.
- At most three lifetime attempts with database-owned bounded exponential backoff/jitter and provider retry hints. Permanent validation errors fail; stale/closed/revoked work cancels. Repository claims enforce configured limits across processes; provider admission is shared and survives broker/worker restarts. Expired-worker recovery closes old attempts and schedules a fresh generation.
- New canonical heads disable prior completed results and cancel obsolete unfinished work. Future publication eligibility checks current local state; no actual publication is implemented, and a future writer must recheck GitHub before writing.
- Correlate API request UUID through outbox and worker job/attempt logs using allowlisted metadata only. Development-only inspection/retry requires explicit opt-in, development environment and paired grants, preserves execution history and remaining attempts, and rejects inaccessible/stale/completed/exhausted jobs.
- Prove signed event → actual Redis → actual Celery consumer → isolated Ruff/mock engine → PostgreSQL, including duplicate deliveries, broker-data loss/connection failure, concurrency, stale results, revocation, worker-loss simulation, throttling, manual retry and migration/metadata agreement. No real GitHub/model request, cloud resource or unrequested service.

Final verification record (2026-11-07 client date; Windows/PowerShell, Python 3.12.6, uv 0.13.7, digest-pinned PostgreSQL 17/Redis 8.2.3/Ruff 0.17.4):

- `uv --cache-dir .cache/uv run --locked --offline python scripts/test_backend.py -q --cov=shrike --cov=shrike_api --cov=shrike_worker --cov-report=term --tb=short`: **307 passed in 55.43 seconds, 91% statement coverage**. Includes prior phases and new outbox/queue, PostgreSQL migration up/down/up/metadata, canonical snapshot processing, explicit attempts/results, repository collision/duplicate claims, stale canonical heads and eligibility invalidation, revocation, exponential retries/exhaustion, expired-worker recovery/fencing, provider window scheduling, guarded actual CLI retry/inspection, and log/privacy tests.
- Real transport tests use authenticated disposable Redis and an actual in-process Celery solo consumer, not eager mode. Signed ASGI webhook acceptance, raw-byte HMAC, real isolated Ruff and deterministic mock review produce one stored finding and one execution. Duplicate deliveries/identities are harmless; deleting only the random test broker namespace recovers from PostgreSQL. An actual loopback connection refusal leaves the HTTP receipt accepted and outbox pending. Focused real transport checks: **3 passed in 17.08 seconds**. Linux prefork deployment remains manual/unperformed.
- Initial tests exposed a too-long test namespace and shared Celery task registration leaking callbacks between app instances. Namespace bounds were respected and task registration made app-local; regressions cover isolation. Logging capture also exposed stale streams; safe dynamic stderr emission now prevents closed-stream fallback from echoing raw messages/exceptions. Initial lint/type issues were corrected before passing checks.
- `ruff check .` and `ruff format --check .` passed (**110 files**); strict `mypy` passed (**96 source files**); `uv lock --check --offline` passed (**62 packages**). All were run through `uv --cache-dir .cache/uv run --locked --offline` except the lock command. Hygiene validated **131 tracked/nonignored files, 14 Markdown documents, 60 local links and 63 placeholder-only example settings**; original AGENTS instructions are preserved, domain/application import boundaries hold, and no stale branding, conflict markers or private-key blocks were found. `git diff --check` and default/queue `docker compose --env-file .env.example ... config --quiet` passed; `.env`, caches and the separate WSL environment are ignored. Disposable test/scanner containers remaining: **zero**. Celery **5.6.3** and redis-py **6.4.0** are directly pinned; dependency installation used approved registry access, never analyzed-repository dependencies. Celery's official Redis/configuration documentation informed JSON-only/late-ack/visibility settings; PostgreSQL recovery is authoritative beyond broker behavior.
- The hardened Compose queue profile was actually started in a uniquely named temporary project with generated process-only passwords/random loopback port: authenticated ping and AOF passed under non-root/read-only restrictions. Its exact container/network/volume were removed. The first verifier expected byte keys from `config_get`; it was corrected to accept the client's decoded keys before the successful check. No persistent user stack or GitHub account was configured. The existing `.env` was never read/edited.

Commands and remaining manual steps: [async-processing.md](runbooks/async-processing.md). Start a persistent database/Redis only deliberately, migrate to `0005_execution`, configure the selected test App separately, then run dispatcher and host worker. Automatic queued AI is mock-only. Native Windows threads are development-only; Linux prefork/process-kill deployment and cloud runner compatibility are unperformed. Automatic orphan-container cleanup/retention, hosted queue spending, publishing (5B), dashboard, CI and cloud remain deferred. Git history/task report record the feature commits and completed-phase push after staged validation.

## Phase 6: GitHub REST adapter and independent publication (formerly 5B)

The user requested Phase 6 publication on 2026-11-07; [ADR 0005](adr/0005-github-publication.md) records the naming/scope rebaseline and independent operator execution. Extend the Phase 3 read-only GitHub adapter with advisory reviews and publication reconciliation. Add Pull requests write permission only when this publishing phase is implemented and explicitly configured; retain scoped short-lived credentials and mocked contracts. No write permission or publishing endpoint is present in Phase 3.

Acceptance criteria:

- Mocked HTTP tests cover token expiry, authorization denial/revocation, API pagination, fork-content access, rate limits, transient failure, invalid inline locations, and current-revision checks.
- One eligible current run produces one advisory summary with no more than ten valid inline comments. No-comment/partial/static-only/mock-assisted results are labeled accurately.
- Superseded/closed/revoked work cannot knowingly publish. Test revision changes before and during publication, and document the unavoidable external-write race.
- A lost response after a simulated successful write reconciles by App identity/marker to the existing review. An unresolved outcome remains `uncertain`; it is never blindly reposted or represented as success.
- Posting retries use a separate bounded publication policy and do not rerun completed analysis. Duplicate tasks cannot initiate concurrent writes.
- Document GitHub App registration, exact permissions/events, private-key mounting, callback/webhook URLs, secret generation, optional HTTPS tunnel, and removal/revocation cleanup as manual steps.
- A real smoke test is optional and requires separate authorization and credentials. Record it as unperformed until an actual test App/repository event succeeds; mock contract tests alone do not establish real compatibility.

Implementation and verification (2026-11-07 client date):

- Implemented a report-only CLI over completed persisted reports; publishing additionally requires explicit live/enabled settings, paired repository grants and `--publish`. Worker completion never publishes; no hosted model, public mutation API, dashboard or cloud work is added.
- Added a bounded quality-filtered advisory summary, up to ten new-side inline comments and actionable summary fallback for deleted/context/invalid locations. Only medium-or-higher correctness/security/reliability findings with confidence >= 0.85 are selected. Mock/partial/static-only coverage is disclosed; evidence/source is omitted and untrusted prose is escaped.
- Added minimal repository-scoped App read/write token scopes and no-retry COMMENT-only writes. Full bounded pagination and authenticated App-bot/marker/SHA checks prevent known duplicate reviews. Durable write intents, separate publication attempts/leases, external IDs and uncertain/partial/stale states preserve failure history independently from analysis.
- Migration `0006_publication` preserves previous jobs and adds `review_publications`; API readiness requires the new revision. Disposable upgrade/downgrade/upgrade and metadata comparison are included in verification.
- Initial targeted publication/migration run: **20 passed, 4 failed**; corrected a newly inserted due-time race and stale-outcome precedence. Initial full run: **343 passed, 1 failed**, 91% statement coverage; the pre-existing ingestion test put `available_at` exactly at the container clock's now while polling with the host clock. Its synthetic due time now uses one second in the past. No runtime ingestion retry semantics or counters were changed. Initial formatting/type issues and duplicate test-module naming were corrected before final validation.
- Final executed checks on Windows, Python 3.12.6 and Docker Desktop Linux engine 29.9.2:
  - `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_backend.py -q --cov=shrike --cov=shrike_api --cov=shrike_worker --cov-report=term --tb=short`: **349 passed in 67.03 seconds, 91% statement coverage**. Includes upgrade/downgrade/upgrade/metadata agreement, real signed-event/Redis/Celery/isolated-Ruff/mock-AI-to-independent-publication, CLI opt-ins/report-only privacy, API failure/partial ID recovery, stale heads/base/closed/draft/fork checks, revocation/generation changes, concurrent leases, before/after-intent crash recovery, uncertain absent/pending/confirmed reconciliation and idempotency.
  - `uv --cache-dir .cache/uv run --locked --offline --no-sync ruff check .`: **passed**.
  - `uv --cache-dir .cache/uv run --locked --offline --no-sync ruff format --check .`: **122 files already formatted**.
  - `uv --cache-dir .cache/uv run --locked --offline --no-sync mypy`: **106 source files passed**.
  - `uv --cache-dir .cache/uv lock --check --offline`: **passed, 62 packages resolved**; no dependency changes or installations.
  - `docker compose --env-file .env.example config --quiet`: **passed**, without starting persistent services.
  - Docker was initially stopped and then required sandbox-external engine access; the first attempted integration setup did not run tests. After starting Docker, all test databases/containers were disposable and cleaned by the runner.

The [publication runbook](runbooks/github-publication.md) includes test repository/App permission-upgrade instructions, private local preview, explicit publish commands, duplicate/stale/revocation checks, metadata inspection, migration precautions and uncertainty investigation. Real App registration/permission consent, tunnel, live PR creation, actual GitHub publication and manual end-to-end smoke validation remain **unperformed**; live verification is optional and separate from this local/mocked phase gate. Automated publication scheduling, retention and production deployment remain deferred. Git history and the task report record feature commits and any completed-phase push after staged validation.

## Phase 7: authenticated SaaS dashboard (formerly 6B)

Implement backend GitHub App user authorization, opaque sessions, server-side access checks, typed frontend API access, and the read-only dashboard. Use mock identities only in local/test mode.

Acceptance criteria:

- Test OAuth state expiry/replay, callback allowlisting, credential expiry and required reauthorization (refresh tokens are deliberately discarded), logout/session revocation, cookie flags, CSRF/Origin enforcement, and production rejection of mock-auth bypass.
- Test two users with different repository access; cross-repository list/detail/finding/metrics requests leak no data. Revocation invalidates known grants immediately; unobserved permission changes expire within the 60-second access-cache bound.
- List repositories/runs, paginate history, filter findings, inspect attempts/coverage/publication uncertainty, and display severity counts, success/failure rates, queue wait, and duration. Define metric denominators/window explicitly and scope them before aggregation.
- Render untrusted finding text safely; no raw HTML, scriptable links, tokens, or private source in client logs. Backend tokens never enter the browser bundle/storage.
- Component/E2E checks cover loading/empty/error/unauthorized/partial/degraded states, keyboard interaction, and desktop/mobile layouts. Type checks and production build pass.

Verified implementation (2026-11-07 client date):

- [ADR 0006](adr/0006-saas-dashboard.md) records the requested phase rebaseline, fixed review policy, encrypted server sessions, one-hour reauthentication tradeoff, Next.js BFF boundary, synthetic demo separation and migration implications. No architecture replacement, hosted service, paid model or unrequested hardening work is added.
- Backend checkpoint: GitHub App OAuth with S256 PKCE and fixed callbacks, single-use five-minute cookie-bound state, opaque HttpOnly/SameSite sessions, encrypted credentials, session rotation/expiry/logout, same-origin POST enforcement and fresh GitHub membership on every read. SQL-scoped history/metrics/detail/evidence/operations respect paired grants and local revocation/access blocking. Migration `0007_dashboard` adds state/session tables and readiness gating.
- `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_backend.py -q --cov=shrike --cov=shrike_api --cov=shrike_worker --cov-report=term --tb=short`: **378 passed in 81.75 seconds, 92% statement coverage**, Windows/Python 3.12.6. Includes migration up/down/up/metadata, mocked OAuth/token exchange, state expiry/replay/cookie binding, encrypted session persistence/rotation/expiry/logout, Origin denial, two-user isolation, inaccessible UUIDs/snippets/metrics, membership/local revocation and authorization outages. Earlier targeted auth/dashboard/migration run: **27 passed in 7.11 seconds**. Backend unit-only run: **175 passed in 2.71 seconds**.
- Backend lint/format/type/lock checks passed: `uv --cache-dir .cache/uv run --locked --offline --no-sync ruff check .`; `uv --cache-dir .cache/uv run --locked --offline --no-sync ruff format --check .` (**137 files**); `uv --cache-dir .cache/uv run --locked --offline --no-sync mypy` (**120 files**); `uv --cache-dir .cache/uv lock --check --offline` (**62 packages**).
- Frontend covers all six requested pages, typed runtime-validated API data through a fixed-origin/allowlisted Next BFF, URL filters/pagination, loading/error/retry/empty states, keyboard-accessible mobile navigation and a credential-free seeded read-only demo. Settings display the fixed review policy and save browser-local density. Stored evidence excerpts and GitHub links are rendered as inert text. The production bundle contains no backend/provider credential configuration. Dependency installation was initially rejected by automatic review under AGENTS.md; the user explicitly authorized the pinned dashboard/test tooling exception with lifecycle scripts disabled. ESLint 9 is retained for current Next plugin peer compatibility; an ESLint 10 trial produced invalid peers and was reverted.
- Frontend verification in `apps/web` (Node 26.3.0, npm 11.2.0, Next.js 16.4.5, React 19.3.1): `npm run lint`, `npm run format:check`, `npm run typecheck` all **passed**; `npm run test`: **10 tests passed in 1.63 seconds**; `npm run build`: **passed**, including optimized compilation, TypeScript and route generation; `npm ls eslint --depth=2`: **passed with compatible peers**. Dependencies are exact/pinned in `package-lock.json`; lifecycle scripts were disabled during installation.
- `npm run test:e2e` with `NEXT_TELEMETRY_DISABLED=1`: **8 passed in 7.5 seconds**, using the production build and installed Microsoft Edge on desktop 1440x1000 and mobile 390x844. Tests navigate review list to file-grouped finding/evidence, filter and page, reset cursors, verify no document overflow, browse repository-specific reviews, persist/reload density, inspect honest unavailable telemetry, exercise mobile keyboard focus/Escape, and refuse demo writes. In-app browser inspection independently confirmed real pagination and the corrected narrow layout; synthetic desktop/mobile screenshots were visually inspected.
- Initial frontend checks found one overly broad test alert selector and lint/style issues, corrected before verification. Initial E2E runs had 5/6 then 7/8 passes because a visually hidden table label escaped the scroll container and widened mobile layout, disrupting emulated pointer hit testing. Establishing the table scroll container as the containing block fixed it; the same pointer test now passes and an explicit overflow assertion protects the boundary. Initial restricted Windows test cleanup required stopping only task-owned processes; the final unrestricted run exited normally. No failed check was bypassed or represented as passing.
- Backend checkpoint committed as `525302c` (`feat(auth): add server sessions and scoped dashboard read APIs`). The frontend checkpoint/phase push are recorded in Git history and the task report after final staged review. The local phase is verified; full production SaaS hosting/authentication compatibility is not claimed.
- [dashboard-local.md](runbooks/dashboard-local.md) documents exact demo/live setup, test commands, repository-scoped metrics, operational telemetry limits and manual validation. Real GitHub OAuth/App setup and live end-to-end verification remained **unperformed** at this phase; a first live sign-in is recorded under "Live verification". No paid AI call, private-code fetch, cloud deployment, global worker heartbeat or broker health claim is made.

## Phase 7B: local MVP hardening and demonstration

Complete the reproducible offline workflow, failure drills, privacy checks, operational metrics, and honest portfolio evidence. This is the local MVP release gate, not a production-hosting claim.

Acceptance criteria:

- From a clean checkout, documented commands run migrations and a signed synthetic event through the full pipeline into mock GitHub publication and an authorized dashboard view.
- Ten bounded synthetic jobs at concurrency 2 meet the p95 60-second mock target; attempts respect the 180-second deadline. Record hardware, fixture sizes, measured timings, and misses.
- Repeat duplicate-delivery, DB/broker outage, lost-broker-message, worker-kill, stale-lease, revocation, malformed-model, scanner-timeout, and ambiguous-publication drills with recorded outcomes.
- Liveness/readiness and internal backlog/retry/duration/uncertainty metrics work. Log capture confirms no source, prompts, credentials, repository names/paths, or raw webhook bodies.
- Test retention boundaries: 30-day review-content purge with content-free identity tombstones still preventing replay, 7-day terminal delivery purge, active-work protection, 24-hour removed-repository content purge, and abandoned-temp cleanup. Document full-erasure/reset implications and 14-day log rotation; verify the selected local mechanism.
- Document setup, restart/recovery, retry exhaustion, publication investigation, retention, database backup/restore, and migrations. Demonstrate restore into an ephemeral database using synthetic data.
- CI runs all relevant unit/integration/E2E/security/build checks without paid services or real secrets. Document any intentionally manual checks as unperformed until executed.
- Publish a local demo script, architecture explanation, screenshots using synthetic data, and measured limitations. Clearly distinguish offline demonstration from separately verified real GitHub behavior.

## Phase 8: production-readiness testing and measurable evaluation

The user requested this phase on 2026-11-07. [ADR 0007](adr/0007-system-evaluation.md)
rebaselines the earlier hosted-operations scope to 8B without advancing into
retention, backup automation, cloud or real-model calls.

Acceptance criteria:

- A single repeatable CI-ready command runs backend unit/database/security and
  failure tests, actual process-loss recovery, frontend checks/build/E2E and
  bounded API/queue load tests with deterministic mocks.
- A labeled clean/flawed synthetic corpus measures one-to-one exact-line
  precision, recall, extra predictions/false positives, latency and reliable
  mock cost, with machine-readable reports and explicit regression floors.
- `docs/EVALUATION.md` and `docs/PERFORMANCE.md` describe actual environment,
  methodology, limitations, unperformed checks and three measured weaknesses.
- Generated results remain in ignored private output directories; no source,
  prompts, credentials or host identity enter quality/load JSON. Hosted
  evaluation remains separately opted in, cumulatively budgeted, request-capped
  and persistently rate-limited; automated checks make no real calls.

Verified evidence, 2026-11-07 local time (report timestamps 2026-11-08 UTC):

- Implemented `scripts/verify.py`, `scripts/benchmark.py`, browser secret scan,
  a 32-change/16-label corpus with reviewed rationales and a canonical-hash
  regression floor, exact-line one-to-one scoring, content-free JSON reports,
  bounded real HTTP/Redis/Celery/Ruff loads and an actual owned-process kill test.
  Hosted operator evaluation adds durable one-per-minute admission before paid
  reservation; its mocked test confirms zero reservation/outbound calls on denial.
  No dependency installation, schema migration, application architecture replacement
  or real external request was needed.
- Full command executed:
  `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --frontend --benchmarks --output-dir .cache/phase8/verified`:
  **all 13 steps exit 0**, `checks.json complete=true`; backend **384 passed,
  3 intentional benchmark skips in 94.25 s, 91% statement coverage**. Frontend
  lint/format/type checks and production build passed; **10 component tests in
  3.48 s**, **8 desktop/mobile E2E in 9.0 s**, **33 browser chunks with zero forbidden
  secret/canary matches**, and **3 load checks passed in 37.21 s**. Playwright JSON
  records 8 expected/0 unexpected/0 flaky/0 skipped tests. No browser source changed.
- Final backend/evaluation/load command after adding the durable throttle test and
  enriched tool-version metadata:
  `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --benchmarks --output-dir .cache/phase8/final`:
  **all 6 steps exit 0**, `checks.json complete=true`; **385 passed, 3 intentional
  skips in 77.06 s, 91% coverage**; **3 load checks passed in 40.23 s**. The full
  backend suite includes ephemeral migration up/down/up and metadata agreement,
  scoped authorization, HMAC/duplicates/malformed/permission failures, broker loss,
  concurrent claims, worker/process loss, stale fences/heads, injection/privacy,
  malformed/low-confidence model findings and ambiguous independent publication.
- The subsequent runner environment-hardening tests mock all subprocess commands:
  `uv --cache-dir .cache/uv run --locked --offline --no-sync pytest tests/unit/test_verification.py -q -p no:cacheprovider --basetemp=.cache/phase8/verification-unit-tmp --tb=short`:
  **2 passed in 0.08 s**. They verify inherited credentials/persistent URLs are
  removed, mock/CI modes are forced, failed commands stop execution and unrun
  planned checks cannot be reported as complete. This is separate from the
  385-test full-suite count.
- Final labeled metrics: **14 TP, 2 FP, 2 FN; precision/recall/F1 0.875;
  clean-case FP 2/17 (11.76%); zero wrong-line predictions; p50 469 ms/p95 532 ms**.
  Cold per-case cache, real isolated Ruff, mock AI only; estimated model cost
  **$0.000000**, hosted/infrastructure costs unknown/null. The gate passed against
  the pinned corpus and reviewed baseline. These are small-corpus observations,
  not general real-model quality claims.
- Final loopback HTTP: **120 requests, concurrency 8, 0 unexpected responses,
  0.281 s window, 427.05 requests/s; accepted-webhook p95 47 ms**. Final queue
  capacity: **10/10 completed, concurrency/peak 2, 13 attempts, p95 13.799 s**
  (<60 s local target), longest attempt below 180 s. Default-60-RPM contention
  with one-second test backoff: **9 completed/1 failed (`provider_throttled`),
  18 attempts, max 3, p95 17.740 s**. Rate 6000 capacity and shortened backoff
  are explicit test settings, not production configuration changes.
- Final lint/type validation: `uv --cache-dir .cache/uv run --locked --offline --no-sync ruff check .`
  **passed**; `ruff format --check .` (same uv prefix) and `mypy` **passed**
  (**128 source files** for mypy). `uv --cache-dir .cache/uv lock --check --offline`
  **passed, 62 packages**; `docker compose --env-file .env.example config --quiet`
  **passed**. No locks/dependency versions changed.
- Environment: Windows x64/Python 3.12.6, AMD Ryzen 5 7600X (6 cores/12 logical),
  Docker Linux engine 29.9.2 (12 CPUs, 16,285,208,576 VM memory bytes), Node
  26.3.0/npm 11.2.0, installed Edge. Reports include installed backend versions.
  Results remain ignored under `.cache/phase8/final` and `.cache/phase8/verified`;
  generated artifacts/secrets are not committed. Initial restricted cache/temp
  failures and two prototype queue timeouts are disclosed in PERFORMANCE.md.

[EVALUATION.md](EVALUATION.md) identifies the three priority weaknesses: missed
security/data-flow issues, reachability false positives, and admission consuming
bounded execution attempts. [PERFORMANCE.md](PERFORMANCE.md) records fixtures,
denominators, environment, run variance and limits. This phase is verified to
its requested repeatable local/mocked testing scope. Linux Celery prefork kill
limits, realistic sustained/large-diff loads, live GitHub/OAuth/publication/model
compatibility, hosted CI execution and production deployment remain **unperformed**.
Retention, backup/restore automation, scanner orphan cleanup and full operational
telemetry remain uncompleted 7B/8B/9 work; no production-readiness certification is
claimed. Git history and the task report record the authorized commit/push.

## Phase 8B: optional hosted LLM provider operations

Separate requested follow-up after local MVP hardening (Phase 7B) for real model quality evaluation and operational billing reconciliation/audit/restore workflows. Phase 4 now implements the guarded OpenAI adapter, model configuration, spending gate and capped evaluation command under ADR 0003. The original gates below remain the target for mature hosted operation; mocked contracts are not evidence of real account/model compatibility. Reverify current `gpt-6-luna` support/pricing and all egress/billing assumptions before any separately authorized live batch. No tools or autonomous fixes.

Acceptance criteria (all automated checks use fake model transports/responses and disposable PostgreSQL):

- Live mode defaults off, mock mode never reads/requires a key or calls a provider, and CI/test processes refuse live mode. A key/model name alone cannot enable paid dispatch. All ordinary development and automated evaluations remain mock-only.
- Implement and test provider/token-counter/pricing/ledger ports without model-specific business logic. Verify configurable input/output/context/diff/concurrency/timeout and per-review cost limits; enforce one global live call and one paid attempt by default. Disable SDK/HTTP/queue hidden retries; any separately enabled bounded retry requires a fresh reservation and consumes review/evaluation allowances.
- Import/reconcile known prior/external development spend, then enforce cumulative $7.50 warning and $9.00 hard stop within the approximate $10 total budget. Validate threshold order and prevent implicit resets/top-ups. Test exact threshold equality, over-budget refusal with zero outbound calls, and parallel workers competing for the last allowance.
- Create versioned official-pricing snapshots with exact model/tier/region/currency, all billable categories, verification/expiry times, and safe complete-request token bounds. Recheck current official prices when implemented/enabled; no guessed rates, assumed cache discounts, or timeless hardcoded prices. Missing/stale prices, unknown token bounds, unavailable ledger, or unsupported charges fail closed.
- Add ledger migrations and verify upgrade/down/upgrade against disposable PostgreSQL. Use exact monetary arithmetic, unique call/attempt identities, atomic reservation/settlement, durable dispatch intent and global slots, and nullable actual reported usage distinct from estimates. Keep content-free spending records independent of job deletion and retention; test restart, duplicate settlement, restore/reconciliation guards, and purge behavior.
- Inject crashes before/after dispatch and before settlement, timeouts, missing usage, malformed output with valid usage, and unexpected actual cost overruns. Potentially billed requests retain full uncertain reservations and appropriate live slots; lease expiry cannot refund or replay them. Stop live work on accounting discrepancies. Test bounded explicit retry accounting without a real request.
- Add an operator-only live evaluation command with separate explicit opt-in, mandatory finite request cap (default 0), persistent session/counter across restart, synthetic/public corpus, and the same global/per-review budget. Count each dispatch attempt including retries; never run it in CI. A future live batch requires explicit task authorization and reports observed quality/usage honestly; mock results prove only orchestration.
- Capture synthetic secret/source sentinels to prove logs/errors contain no keys, prompts, source, sensitive payloads, or raw provider bodies. Provide manual pricing/usage reconciliation, budget-warning, uncertain-charge, backup/restore, and opt-in setup steps. Document external-account billing limitations and do not claim an invoice ceiling or account balance.

Phase 8B remains a **separate future operational follow-up**. The Phase 4 adapter/ledger/evaluation command does not establish model quality, exact tokenizer compatibility, automatic billing reconciliation, stale-backup detection, an invoice ceiling, or live production readiness. No real OpenAI call has been performed.

## Phase 9: optional private AWS deployment and telemetry

Status: **in progress, not deployed**. The user approved configuration and local
validation of the us-east-1 private MVP topology under [ADR 0008](adr/0008-optional-aws-deployment.md),
including trusted pinned tooling. This authorization excludes AWS spending,
bootstrap/provisioning, image publication, Terraform apply and live integrations.
No automatic phase push is authorized while deployed gates remain incomplete.

Implemented:

- Separate bootstrap/demo/production roots, shared network/data/runtime/scanner/
  observability modules, pinned portable provider locks and placeholder examples.
  Private Fargate API/web/worker/dispatcher, one NAT/ALB/scanner, Single-AZ managed
  PostgreSQL/Redis, TLS/IAM, scoped task/OIDC roles and protected state/data.
  Application desired counts default zero; applying the remaining topology still
  incurs costs. Secrets Manager values are populated outside Terraform.
- Deadline-aware S3/SSM scanner adapter preserving Ruff isolation and worker
  fences; bounded/validated source/results, UUID-only commands, duplicate/expired
  job handling and multi-layer cleanup. Verified-TLS Redis IAM credentials refresh
  on producer/consumer connections without replacing the durable PostgreSQL queue.
- Non-root/read-only pinned containers and TLS proxies, serialized migrations,
  safe explicit DB bootstrap, immutable release tooling, bounded rollout/rollback
  with revision verification and no automatic database downgrade or accounting reset.
- Credential-free PR checks/builds and protected manual OIDC publish/deploy
  workflows with SHA-pinned actions; no apply workflow. Optional sanitized OTel,
  CloudWatch dashboard/alarms, encrypted SNS and $200/$250 budget notifications.
- [Runbook/diagram](runbooks/aws-deployment.md), [resource inventory](../infra/terraform/README.md),
  [cost model](AWS_COSTS.md) and [local evidence](validation/phase9-local.md).

Locally executed evidence (2026-11-07/08 UTC): provider-schema validation and
seven mocked Terraform plans across all roots; actionlint; actual local container
builds, migration/TLS/non-root/read-only smoke and isolated collector startup/
shutdown. Regression tests cover scanner authorization/timeout/cleanup/untrusted
results, Redis certificate rejection/refresh/real scoped ACL transport, migration
locking, telemetry protobuf privacy and mocked release/rollback failure paths.
Exact final commands/counts/environment are recorded in the linked validation note.

Remaining phase gates, all **unperformed**: separately approved real account plans
and apply/bootstrap; protected GitHub environment/OIDC enforcement; actual image
publication and Actions execution; EC2 AMI/user-data/SSM behavior; managed Redis
IAM and 12-hour reconnect; DNS/ACM/HTTPS target checks; secret rotation; alarms/
dashboard delivery; backup restore; synthetic live GitHub-to-cloud review and
Fargate/scanner interrupted-job recovery; measured AWS performance/billing and
reviewed teardown. The approximate $205–270/month range remains a planning model,
not an invoice or measured cost. Single-AZ/NAT/scanner capacity is intentionally
not a highly available production architecture.

## Current manual steps and remaining work

Phases 2-8 are verified to their documented local/mocked scope. Phase 9 adds
optional cloud configuration and CI workflows with local evidence, while deployed
acceptance remains incomplete. No persistent user stack, live App/model setup
or published feedback is claimed. The first hosted CI run passed on 2026-11-28
(see "Hosted CI" below). Remaining foundations, optional
Semgrep, live publication/OAuth, dashboard hardening, accounting/retention, backup
restore and cloud acceptance remain separate manual/authorized work. Mocked cost
tests do not establish an API balance or invoice ceiling.


## Final phase: portfolio readiness and handoff

Requested and verified 2026-11-08 to **local/mock portfolio scope**, not deployed
production readiness. This phase does not close retention/backup/live/cloud gates
or authorize provisioning, paid model requests or publishing GitHub feedback.

Delivered evidence:

- [README](../README.md) explains the problem, implemented solution, current stack,
  architecture diagram, measured outcomes, source map and explicit limits.
  [ARCHITECTURE.md](ARCHITECTURE.md) now describes actual flows/schema/ports rather
  than proposed Semgrep/services or obsolete identity/state claims.
- [QUICKSTART.md](QUICKSTART.md) separates the credential-free seeded UI, real
  local mock pipeline tests and the older seeded API. New disposable integration
  coverage verifies migration/metadata agreement, seed twice, readiness and scoped
  reads. Stale schema/table counts and inactive example variables were corrected.
- [DEMO.md](DEMO.md) provides a short walkthrough, three visually checked synthetic
  screenshots and an actually executed one-finding mock CLI example. The controlled
  screenshot command uses its own loopback server/fresh context and blocks external
  browser requests. Only requested public portfolio images are committed.
- [DECISIONS.md](DECISIONS.md), [BENCHMARKS.md](BENCHMARKS.md),
  [SECURITY.md](../SECURITY.md) and [HANDOFF.md](HANDOFF.md) provide tradeoffs,
  methodology/limitations, privacy/deployment/teardown links and three defensible
  resume bullets. Historical ADRs and measurements retain their dated context.
- Audit fixes: invented UI review/Semgrep/timing data is explicitly labeled;
  fake GitHub links are replaced with demo locations; the inactive workspace
  chevron is removed; storage/session failures are visible and sanitized. New
  component/E2E assertions protect those boundaries. Two immediate-dispatch test
  assumptions became bounded polling without modifying production queue semantics.

Checks actually executed:

`uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --frontend --benchmarks --output-dir .cache/portfolio/final`
completed all 13 steps with exit 0 and `complete=true`: **427 backend tests passed,
3 intentional benchmark skips, 89% statement coverage; 15 frontend tests; 8 desktop/
mobile E2E; frontend lint/format/types/build; 33 browser chunks with zero forbidden
secret/canary matches; 3 bounded load checks**. Mypy checked 153 source files.
Terraform formatting/schema validation and **seven mocked plans**, actionlint,
clean npm installation/dependency inspection, all three container builds, actual
migration/TLS/non-root/read-only smoke, isolated collector readiness/shutdown and
Compose configuration validation passed. Relative documentation links/anchors and
tracked-tree secret-pattern checks passed. See [PORTFOLIO_AUDIT.md](PORTFOLIO_AUDIT.md)
for exact commands, environment, observed failures/corrections and residual risks.

Final measured repeat: 32 labeled observations, 14 TP/2 FP/2 FN, precision/recall
0.875, clean-case FP 2/17 and zero wrong-line predictions; latency p50/p95 484/531 ms.
Bounded HTTP: 120 requests, 8 threads, 0 protocol mismatches; 427.05 requests/s,
accepted-webhook p95 62 ms. Capacity: 10/10 tiny jobs, 10 attempts, peak 2, p95 8.955 s.
Default 60 RPM burst: 9 complete/1 throttled failure, 17 attempts, max 3, p95 16.962 s.
These use actual local PostgreSQL/Redis/Celery/Ruff and mock GitHub/AI; capacity
uses 6000 RPM admission and both queue loads use one-second test retry backoff.
[BENCHMARKS.md](BENCHMARKS.md) retains prior runs and explains variance/denominators.
No real-model quality, sustained-load SLA, cloud throughput or AWS bill is claimed.

Incomplete follow-ups: independent security/reachability/holdout coverage, separate
admission-wait scheduling, retention/session cleanup/backup restore, live GitHub/
OAuth/publication, real models, Linux prefork kill behavior and all deployed AWS
acceptance. Hosted CI execution remains unperformed. Prior Phase 9 still has no
apply, paid resource or deployed acceptance evidence. Git history/task handoff
record the authorized portfolio checkpoint; no incomplete cloud phase is auto-pushed.

## ADR 0009: queued hosted review and automatic publication

Requested 2026-11-27 to make the automatic pipeline capable of a real end-to-end review.
[ADR 0009](adr/0009-queued-hosted-review.md) records the queued-spending design. The
changes are: the worker builds the guarded OpenAI provider only behind
`AI_QUEUED_HOSTED_ENABLED`, `REVIEW_MAX_CONCURRENCY=1`, the live opt-in/allowlist and fresh
verified pricing, using the shared PostgreSQL ledger (`shrike/hosted.py`,
`shrike_worker/runtime.py`). A completed review is published through the existing
`publish_review` use case when `GITHUB_AUTO_PUBLISH_ENABLED` and its prerequisites are set.
Definitive 401/403/429 rejections settle at zero, and timeouts and missing usage keep the
full reservation. The new `review_cli budget-status`/`budget-reconcile` commands are
operator-only. `shrike.evaluation --live` runs the labeled corpus through the hosted path
inside the existing 5-request session ceiling, with rule-agnostic location metrics and an
`--analyzer none` ablation. All defaults are off, and no migration is needed.

Executed checks (Windows x64, Python 3.12.6, Docker 29.9.2):

- `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --frontend --output-dir .cache/adr0009/verify-1`
  completed all 12 steps: 448 passed/3 benchmark skips, 89% coverage, the labeled
  evaluation unchanged (14 TP/2 FP/2 FN, 0.875), 15 frontend tests, production build,
  browser secret scan and 8 desktop/mobile E2E.
- After a final CLI ordering fix and test, `scripts/verify.py --output-dir
  .cache/adr0009/verify-2` (backend scope) passed: 449 passed/3 skipped, 89% coverage,
  ruff, format and strict mypy (157 files). The frontend was not changed after run 1.
- New tests: `tests/integration/test_hosted_queue.py` covers reserve/settle/no resend on
  redelivery, timeout reservation plus operator reconcile, hard stop before transport,
  zero-settled 429, auto-publish once, publication failure isolation, and no publish for
  unfinished jobs. `tests/unit/test_hosted_gates.py` covers every startup gate, pricing
  freshness, the no-real-client-in-tests guard and auto-publish settings.
  `tests/unit/test_hosted_evaluation.py` covers location scoring, stop on refusal, no
  repeats and CLI refusal. The existing settlement test now expects 429 to settle at zero.

Unperformed when this section was written: GitHub App installation/webhook/publication
against a real repository (since performed with mock AI; see "Live verification"),
dashboard OAuth login, and any real model request or live evaluation. These
remain operator steps in the [live setup runbook](runbooks/live-setup.md). Don't record
them as verified until they actually succeed.

## Hosted CI

The `Local verification` workflow (`.github/workflows/ci.yml`) ran on GitHub for the
first time after `main` was pushed on 2026-11-28: [run 46101956554](https://github.com/allenuh/shrike/actions/runs/46101956554), triggered
by `push` at commit `4e34d35`. The single `verify` job on `ubuntu-24.04` ran from
03:15:21Z to 03:20:14Z, and every step succeeded:

- locked tool installation (uv 0.13.7, `npm ci --ignore-scripts`, Playwright Chromium);
- pulling the pinned disposable-service images;
- `scripts/verify.py --frontend --benchmarks` with `AI_PROVIDER=mock` and live LLM off;
- the mocked Terraform checks;
- actionlint over the workflows;
- building the backend, web and TLS images and the container/collector boundary tests.

This is evidence that the deterministic, mock-only checks pass on a clean hosted runner.
It isn't evidence of live GitHub, OAuth, model or AWS operation. Earlier phase entries
that say hosted CI was unperformed were accurate on their dates and are kept as written.

## Live verification

### 2026-11-29: real GitHub pull request, mock AI

The first end-to-end run against real GitHub, following the
[live setup runbook](runbooks/live-setup.md) with `AI_PROVIDER=mock`. It was performed
by the operator on Windows x64 with every process native (`APP_ENV=development`, worker
`--development-threads`). PostgreSQL 17 and Redis 8.2.3 ran from Compose, migrated to
`0007_dashboard`, and a `cloudflared` quick tunnel forwarded to the API on
`127.0.0.1:8001`. A test GitHub App was installed only on the public synthetic
repository [`allenuh/shrike-throwaway`](https://github.com/allenuh/shrike-throwaway).

- [PR #1](https://github.com/allenuh/shrike-throwaway/pull/1) (head `6c04141`, 3 files,
  37 added lines) plants four defects. The answer key is in that repository's README.
- The first delivery failed with GitHub's "failed to connect to host" because the App's
  webhook URL was wrong. After the URL was corrected, the redelivery was accepted, and
  the `pull_request`/`opened` delivery reached `completed` in about 2 s.
- Review job `9fd71561-…` completed on attempt 1, 6.3 s after creation. Execution:
  `provider=mock`, `model=mock-v1`, `analyzer=ruff-0.17.4-policy-v1`, 6,061 ms, and no
  provider usage (0 spend-ledger entries).
- Findings, compared with the answer key: Ruff `B006` at `pantry/report.py:4` and `F821`
  at `pantry/report.py:19`. Both are correct. There was no finding in the defect-free
  `pantry/format.py`. The two model-only defects (an off-by-one average and
  `eval(input())`) were not detected, as expected, because the mock only recognizes a
  literal `/ 0`.
- Publication: `published` on attempt 1. GitHub shows a `COMMENTED` review from the
  App's bot account at 00:32:07Z with a coverage summary and two inline comments on
  those lines. GitHub data was read back through the public REST API.

Not covered by this run: a hosted model request, the ledger/`budget-status` comparison
with provider usage, the second-commit (stale revision) check, dashboard OAuth login and
live evaluation.

### 2026-11-29: real GitHub pull request, hosted model `gpt-6-luna`

The same setup with `AI_PROVIDER=openai`, `AI_QUEUED_HOSTED_ENABLED=true`, concurrency 1 and
a price profile verified that day against the official pricing page ($0.10/$0.50 per 1M
input/output tokens, Standard tier, `byte_token_bound_approved` set by the operator). The
OpenAI project has a $5/month hard limit. The ledger was initialized with $0.00 prior spend.
Each run was triggered by an empty commit pushed to PR #1.

1. **Head `41e71de`, prompt `review-v1`.** Completed in 11.0 s: `provider=openai`,
   `model=gpt-6-luna`, 1,056 input and 243 output tokens. The ledger reserved $0.001899 and
   settled at $0.000228. The review was published, and the earlier revision's review was
   not reposted. But the model's 2 proposed findings were both rejected by evidence
   validation, so only Ruff's B006/F821 were posted. Two causes: the report stored only a
   rejection count, and the prompt never stated the only accepted security rule name
   (`unsafe-eval-input`). The posted summary also said "0 filtered". Fixed in
   `fix(ai): record why model findings are rejected and state evidence rules`: content-free
   `rejection_reasons` codes, prompt `review-v2`, and a summary sentence for discarded
   findings. Verified with
   `scripts/verify.py --output-dir .cache/rejection-reasons/verify-1`: lint, format, types
   and 453 backend tests pass (3 benchmark skips, 89% coverage), and the labeled
   evaluation is unchanged at 0.875.
2. **Head `705de96`, prompt `review-v2`, worker restarted on the fix.** `completed`, 1,125
   input and 287 output tokens. Reserved $0.001933, settled at **$0.000256**. 0 rejected
   findings. Published as one `COMMENTED` review with 5 inline comments:

   | Planted defect | Found by |
   | --- | --- |
   | `report.py:4` mutable default | Ruff `B006` |
   | `report.py:19` undefined `lines_out` | Ruff `F821` and the model (`undefined-name`) |
   | `report.py:14` average divides by `len(items) - 1` | Model only (it also noted the single-item division by zero) |
   | `cli.py:7` `eval(input(...))` | Model only (`unsafe-eval-input`, high) |
   | `format.py` (no defect) | Nothing flagged |

Ledger after both runs: 2 settled entries, $0.000484 cumulative, nothing uncertain. The
operator has not yet compared this with the OpenAI usage page.

Known issue found by this run: the model's `undefined-name` and Ruff's `F821` on the same
line are not merged because their rule names differ, so line 19 receives two comments.

This is one synthetic PR whose defects were planted by the same author who wrote the
answer key. It shows that the hosted pipeline works end to end. It is not a precision or
recall measurement. Still unperformed: dashboard OAuth login and the live labeled
evaluation (`shrike.evaluation --live`).

### 2026-11-29: live labeled evaluation, `gpt-6-luna`

`shrike.evaluation --live` over the 32-case corpus with the per-session ceiling raised to
32 (`feat(ai): raise the live evaluation session ceiling to the corpus size`, approved by
the user, with all checks passing). The method, the merged 29+3 result and its limits
are in [EVALUATION.md](EVALUATION.md), "Recorded hosted result". In summary:
model+Ruff found 16/16 defect locations with 0/17 clean cases flagged, and the model
alone found 11/16 with no false positive. The total cost was $0.004170 for the
evaluation and $0.004654 cumulative in the ledger, with none uncertain. The two
re-runs that were refused by replay protection (`paid_call_already_dispatched`) spent
nothing and are kept as refused attempts in `.cache/live-eval/`.

### 2026-11-29: duplicate-finding fix verified live (prompt `review-v3`)

After `fix(ai): merge model findings that duplicate a static finding` (461 backend
tests, all checks passing) and a worker restart, PR #1 head `b943950` received one
comment per planted defect (4 rather than 5), with B006/F821 corroborated by Ruff and
the model. Full 32-case reruns: model+Ruff location 16/16, 0/17 clean flagged, strict
P/R 0.94/1.00. The model-alone result is inflated because the prompt names the
corpus's rule families (see [EVALUATION.md](EVALUATION.md)). Cumulative ledger: 127 calls,
$0.010300, none uncertain.

### 2026-11-29: dashboard sign-in with GitHub

With `$EnableDashboard = $true` in the Windows helper (`scripts/live_env.example.ps1`),
the API was restarted with `GITHUB_USER_AUTH_ENABLED=true`, `ENABLE_DEV_AUTH=false`,
the App's client secret and a persistent Fernet key. The web server ran in a separate
terminal with no backend secrets (`SHRIKE_WEB_MODE=live`, loopback origins). The
operator signed in at `http://127.0.0.1:3000/login` with GitHub and signed out twice.
`dashboard_sessions` then held one active session (encrypted user token, one-hour
expiry). The two signed-out sessions had their stored tokens removed and their expiry
set to the sign-out time. Token values were never printed. The operator reported that
the dashboard listed only `shrike-throwaway`, although the same GitHub account owns other
repositories, including `shrike`. After sign-out, back and reload did not restore
access. Not yet performed: a second account, guessed UUIDs and access removal.
