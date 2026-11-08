# Portfolio audit and verification

Executed 2026-11-08, Windows x64, Python 3.12.6/uv 0.13.7, Node 26.3.0/npm 11.2.0,
Docker Linux engine 29.9.2, 12 logical CPUs and installed Edge. This is a local
engineering audit and portfolio handoff, not a third-party penetration test,
production readiness certification, fresh CVE assessment or hosted CI result.

## Scope and findings

The baseline inventory covered 291 tracked paths: application code, migrations,
tests/fixtures, manifests/locks, CI, Terraform, runbooks, requirements and ADRs.
Static text/import/configuration scans were combined with targeted source review,
actual tests and browser inspection. Dependencies/vendor trees, ignored secret
files and real user data were excluded. Historical ADRs/phase results retain
their original dated context; current guides and architecture describe current code.

| Audit area          | Finding / resolution                                                                                                                                                                                                                                                                                                                              |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Setup               | Backend runbook referenced schema 0005 and 13 tables; corrected to 0007/16. Added a disposable migration → seed twice → scoped API test. Quickstart distinguishes UI fixtures, the older API seed and actual mock pipeline tests                                                                                                                  |
| Unused dependencies | Reviewed direct Python/JS imports and configuration/peer uses; no safe removable declared dependency identified. Exact locked install succeeds. npm still lists two optional WASM artifacts (`@emnapi/runtime`, `@img/sharp-wasm32`) as extraneous after clean install; they are not direct product dependencies. No speculative lockfile surgery |
| Toolchain           | ESLint 9.39.5 is deprecated but retained for the pinned Next/plugin peer compatibility already documented. `npm ls --all`/`--depth=0` exit 0. A coordinated future dependency/security update remains appropriate; no claim that all transitive packages are vulnerability-free                                                                   |
| Hardcoded secrets   | Current tracked-tree credential/private-key pattern scan found no matches. Example settings contain placeholders only; inactive aliases/future controls were removed. Real `.env`, PEMs, state/plans and generated outputs were not committed. This was not an exhaustive Git-history or third-party secret audit                                 |
| Claims              | Removed implemented-as-planned wording, nonexistent Semgrep/runtime directories, automatic-retention implications, incorrect lease/message descriptions and obsolete readiness/setup claims. AWS, live GitHub/OAuth/model checks and hosted CI remain explicitly unperformed                                                                      |
| Demo truthfulness   | Seeded UI findings/timings are now explicitly illustrative, not engine results. Semgrep absence is visible. Fake GitHub PR/source links became noninteractive demo locations; real finding links retain external-link protections                                                                                                                 |
| UI interactions     | Removed a workspace-switcher chevron without an action. Blocked density storage now reports failure instead of silently doing nothing. Session lookup failure no longer appears as connected integration state; errors remain sanitized/retryable                                                                                                 |
| Automated coverage  | Added blocked-storage/session-failure tests, demo disclosure/no-fake-link assertions and the migration/seed/API quickstart test. Desktop/mobile E2E retain filtering, pagination, keyboard/mobile navigation, settings persistence and denied demo writes                                                                                         |
| Asynchronous timing | Two baseline integration assertions expected immediate dispatch after webhook acceptance. Replaced with bounded polling of the normal dispatcher; no job counters, due times, leases, retry policy or production code were changed                                                                                                                |
| Unhandled errors    | Audited HTTP/provider/queue/publication/client boundaries against their failure tests; fixed the observed preference/session UI cases. Screenshot capture has an owned server, readiness check, off-origin request blocking and bounded process cleanup. This does not prove the absence of every error                                           |
| Documentation       | Replaced the stale architecture/layout with implemented flows; added README, quickstart, walkthrough, decision guide, benchmark summary, security policy and handoff. Deployment/rollback/teardown remain in the existing approval-bounded AWS runbook. Relative links/images are checked; external sites were not revalidated                    |

## Final executed checks

All commands below were executed. “Passed” describes their local scope only.
The full workflow produces machine-readable results in ignored task-owned output
directories; only requested, visually reviewed public demo screenshots are committed.

| Command                                                                                                                                                                                        | Observed result                                                                                                                                                                                                                                                                        |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --frontend --benchmarks --output-dir .cache/portfolio/final`                                               | All 13 steps exit 0, `checks.json complete=true`; 427 backend tests passed/3 intentional benchmark skips, 89% statement coverage; 15 frontend unit/component tests; production build; 33 browser chunks with zero forbidden secret/canary matches; 8 desktop/mobile E2E; 3 load checks |
| Same workflow with `--output-dir .cache/portfolio/verified`                                                                                                                                    | Earlier repeat also completed all13 steps: 426 backend tests before the new setup test, 14 frontend tests before the session-error test, 8 E2E and 3 load checks. Results are not added together as independent coverage                                                               |
| `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_backend.py tests/integration/test_celery_pipeline.py -q --tb=short --basetemp=.cache/portfolio/queue-race`      | 3 passed after the timing-assertion fix                                                                                                                                                                                                                                                |
| `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_backend.py tests/integration/test_demo_quickstart.py -q --tb=short --basetemp=.cache/portfolio/demo-setup`      | 1 passed; migration/metadata check, seed/idempotence, readiness, denied unauthenticated read and scoped authenticated repository read                                                                                                                                                  |
| `npm ci --ignore-scripts --cache ../../.cache/npm` in `apps/web`                                                                                                                               | Clean pinned install succeeded; deprecation/optional artifact observations above retained                                                                                                                                                                                              |
| `npm ls --all --json` and `npm ls --depth=0` in `apps/web`                                                                                                                                     | Exit0; direct dependency/peer inspection completed, with the optional artifacts noted above                                                                                                                                                                                            |
| `npm run build` and `npm run demo:screenshots` in `apps/web`                                                                                                                                   | Build succeeded; 3 fresh synthetic screenshots generated, visually inspected at desktop/mobile sizes; browser requests outside owned loopback server blocked                                                                                                                           |
| `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/terraform_checks.py --terraform .cache/phase9/tools/terraform.exe`                                                   | Formatting, backend-disabled initialization and provider-schema validation passed; 7 mocked plans across bootstrap/demo/production passed; no real plan/apply                                                                                                                          |
| `.cache/phase9/tools/actionlint.exe -shellcheck= -pyflakes=`                                                                                                                                   | Workflow syntax/expressions pass; optional ShellCheck/Pyflakes integrations disabled                                                                                                                                                                                                   |
| `docker build --quiet -f infra/docker/backend.Dockerfile -t shrike-backend:phase9 .` and corresponding web/TLS commands                                                                        | All 3 images built locally; none pushed                                                                                                                                                                                                                                                |
| `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_containers.py`                                                                                                  | Disposable migration, API readiness 200/protected history 401, web 200, TLS proxy, non-root and read-only boundaries passed                                                                                                                                                            |
| `uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_collector.py`                                                                                                   | Actual pinned collector readiness and graceful shutdown passed with network disabled; no AWS export tested                                                                                                                                                                             |
| `docker compose --env-file .env.example --profile queue config --quiet` with temporary synthetic DB/Redis passwords                                                                            | Passed; configuration only, no persistent services started and no real `.env` loaded                                                                                                                                                                                                   |
| `uv --cache-dir .cache/uv lock --check --offline`                                                                                                                                              | Passed, 80 packages; no dependency version changes                                                                                                                                                                                                                                     |
| `python -m shrike.review_cli --help`, `python -m shrike.publication_cli --help`, `python -m shrike_worker.queue --help` through the same locked uv prefix                                      | All CLI entry points resolve without a live service/credential                                                                                                                                                                                                                         |
| `python -m shrike.review_cli analyze --snapshot tests/fixtures/analysis/snapshot.json --report .cache/portfolio/demo-review.json` through locked uv, mock explicitly selected and DB URL unset | Completed; one validated literal-zero finding, zero model cost; see [DEMO.md](DEMO.md)                                                                                                                                                                                                 |

The verification workflow includes `ruff check .`, `ruff format --check .`, strict
`mypy` (153 source files), frontend lint/format/types, build and browser checks.
Backend JUnit records 430 collected, 3 skipped, 0 failures/errors, 84.711 s. The separate
load lane passed in 34.49 s. Raw reports are `.cache/portfolio/final/{checks,quality,
coverage,browser}.json`, `backend.xml` and `load/load-*.json`; they are not committed.
New runs must use fresh output paths. Linux executable names omit `.exe`.

## Measurements and failures, without cherry-picking

The final quality run reproduced 14 TP/2 FP/2 FN, 0.875 precision/recall, 2/17 clean
changes with findings and zero wrong-line predictions; p50/p95 engine latency
was 484/531 ms. Final bounded HTTP: 120 requests, 8 threads, 0 protocol mismatches,
427.05 requests/s, accepted-webhook p95 62 ms. Final capacity burst: 10/10 completed,
10 attempts, observed peak 2, end-to-end p95 8.955 s. Default-rate burst: 9 completed,
1 `provider_throttled` failure, 17 attempts, max 3, p95 16.962 s. Both queue scenarios
use a one-second test backoff and 15-byte files; capacity admission is 6000 RPM.
[BENCHMARKS.md](BENCHMARKS.md) records prior/repeated runs and methodology instead
of presenting a production throughput or quality claim.

The first workflow failed before tests because Docker was stopped; Docker Desktop
was started, then the baseline run reported 424 passed/2 immediate-dispatch assertion
failures. After the bounded-polling fix, targeted and full runs passed. A screenshot
build briefly overlapped the verification build and was refused by Next's build
lock; capture was rerun sequentially after the workflow completed. An initial type
check caught a nullable database-name annotation in the new test; it was corrected
before final verification. Failed/incomplete runs remain identifiable in
`.cache/portfolio/initial` and `baseline`; they are not represented as successes.

## Remaining limits

The three measured weaknesses remain missed security/data-flow issues, unreachable
division false positives and admission exhausting execution attempts. Product
retention/session cleanup/backup restore are not automated. Real GitHub/OAuth/
publication, real models, Linux prefork kill limits, AWS provisioning/IAM/SSM/TLS/
Redis reconnect/alarms/restore and hosted CI execution remain unperformed. No paid
model or cloud resource was used. The final portfolio phase does not close these
operational gates or imply a production SLA.
