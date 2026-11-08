# Phase 9 local validation record

Validated 2026-11-07 evening America/New_York / 2026-11-08 UTC. This record covers
configuration and deterministic local tests. **No AWS account calls, real plans,
apply, bootstrap, image push, deployed GitHub Actions job, real GitHub API request
or paid model request was performed.** Tool/provider/image downloads used their
public registries under the explicit trusted-tooling exception.

Environment: Windows 10 AMD64, Python 3.12.6, 12 logical CPUs, Docker Desktop Linux
containers (engine 29.9.2). Shrike uses uv 0.13.7, Node 26.3.0/npm 11.2.0, Terraform 1.17.1, AWS provider 6.72.0,
actionlint 1.7.12; exact image pins are in Dockerfiles/Terraform. The backend image
contains Python 3.12.16. Dependencies, providers and tools are pinned/locked;
initial downloads are excluded from runtime/quality measurements.

## Executed commands and outcomes

Run from repository root; Windows executables are shown. On Linux omit `.exe`.
All test-repository content and credentials are synthetic. Output paths are
ignored, task-owned directories; existing local secret values were not displayed or modified.

| Command | Observed result |
| --- | --- |
| `uv --cache-dir .cache/uv run --locked python scripts/verify.py --frontend --output-dir .cache/phase9/final-validation` | All 12 steps completed: lint, format, mypy, 420 backend tests (3 opt-in benchmark skips), quality baseline, frontend lint/format/types, 13 component/unit tests, production build, browser secret scan and 8 desktop/mobile E2E tests |
| `uv --cache-dir .cache/uv run --locked python scripts/test_backend.py -q --tb=short --junitxml=.cache/phase9/backend-final.xml --basetemp=.cache/phase9/backend-final-tmp` | Later backend regression: 425 passed, 3 benchmark skips, 73.88s; includes new telemetry protobuf/privacy, Redis TLS and scoped transport tests |
| `uv --cache-dir .cache/uv run --locked python scripts/test_backend.py -q --tb=short --junitxml=.cache/phase9/backend-verified.xml --basetemp=.cache/phase9/backend-verified-tmp` | Final combined backend regression: **426 passed, 3 opt-in benchmark skips in 74.21s**, including the corrected non-superuser bootstrap test |
| `uv --cache-dir .cache/uv run --locked python scripts/test_backend.py tests/integration/test_cloud_database.py -q --tb=short --basetemp=.cache/phase9/role-probe-two` | 1 passed: non-superuser owner bootstrap, repeatability, migration default privileges, runtime DML and runtime DDL denial |
| `uv --cache-dir .cache/uv run --locked python scripts/test_backend.py tests/integration/test_cloud_redis.py tests/integration/test_cloud_migration.py -q --tb=short --basetemp=.cache/phase9/cloud-integration-two` | 2 passed: actual Celery/Kombu publish/receive/ack with scoped Redis ACL, foreign-key denial, serialized migration refusal/recovery |
| `uv --cache-dir .cache/uv run --locked pytest tests/unit/test_cloud.py tests/unit/test_cloud_helpers.py tests/unit/test_deployment.py tests/unit/test_cloud_tls.py tests/unit/test_cloud_telemetry.py -q --tb=short -p no:cacheprovider --basetemp=.cache/phase9/final-cloud-unit` | 36 passed: mocked scanner/cloud/release failure contracts, loopback untrusted-certificate rejection, actual SDK protobuf export to loopback sink |
| `uv --cache-dir .cache/uv run --locked python scripts/terraform_checks.py --terraform .cache/phase9/tools/terraform.exe` | Formatting and schema validation for all 3 roots; 7 mocked plans passed (bootstrap 1, demo 3, production 3), no real resources |
| `.cache/phase9/tools/actionlint.exe -shellcheck= -pyflakes=` | All 3 workflows pass syntax/expression checking; optional ShellCheck/Pyflakes integrations disabled |
| `docker build --quiet -f infra/docker/backend.Dockerfile -t shrike-backend:phase9 .` and corresponding web/TLS Dockerfiles | All 3 actual Linux images built locally; none pushed |
| `uv --cache-dir .cache/uv run --locked python scripts/test_containers.py` | Actual disposable PostgreSQL migration; TLS sidecars; API readiness 200/protected history 401; demo web 200; non-root/read-only boundaries passed |
| `uv --cache-dir .cache/uv run --locked python scripts/test_collector.py` | Actual pinned collector starts/stops with network disabled, UID 10001, read-only root and 128 MiB limit; AWS export not tested |
| `uv --cache-dir .cache/uv run --locked python scripts/benchmark.py --output-dir .cache/phase9/load` | All 3 bounded local workloads passed in 36.63s; JSON retained locally; these do not measure AWS capacity |
| `uv --cache-dir .cache/uv pip install --require-hashes --no-deps --only-binary=:all: --target .cache/phase9/lambda-package -r infra/scanner/requirements.lock` | Seven exact hashed SDK wheels installed; packaging dependencies resolve without builds; Lambda execution remains unperformed |
| `docker compose --env-file .cache/phase9/compose-empty.env config --quiet` with an empty test env file and temporary invented DB/Redis passwords | Passed; no services started or credential values printed |

`ruff check .`, `ruff format --check .`, strict `mypy` (152 source files), locked
dependency validation and staged diff/hygiene checks are repeated for the final
checkpoint. Machine-readable `checks.json`, `coverage.json`, `quality.json`,
`browser.json`, JUnit XML and bounded `load.json` remain under `.cache/phase9/`.
They are generated artifacts, intentionally not committed.

The quality regression remains 32 labeled case observations, 14 true positives,
2 false positives and 2 false negatives: precision/recall 0.875, no location errors.
Its local cold-analyzer p50/p95 were 500/796 ms in this run. This is deterministic
mock/static quality evidence, not real-model quality, AWS latency or an SLA.
Historical Phase 8 performance measurements are not relabeled as cloud results.

## Failures found and corrected

- Terraform schema checks found two heterogeneous conditional-object issues;
  filters/shared typed container structures fixed them. Mock plans originally
  needed explicit valid computed ARN/ACM fixtures; assertions now inspect real
  resource configuration and reject mutable/foreign images.
- Container smoke initially referenced an older image without the new migration
  module, then attempted host probing on an isolated internal bridge. Rebuilt
  images and task-network-namespace probes fix the harness without Internet access.
- A fixed startup sleep and 5-second collector stop were unreliable on repeated
  runs (including a nonzero exit). The smoke now waits for an actual OTLP 200
  response, allows a bounded 20-second stop and checks exit 0; five consecutive
  runs passed after the readiness change. This is not a
  guarantee of exporter draining under real AWS failures.
- A real non-superuser PostgreSQL 17 owner test exposed missing migration-role
  membership for default privileges. Bootstrap now grants the owner explicit
  INHERIT membership without SET capability; repeat bootstrap/default table DML
  and runtime schema-denial tests pass. See PostgreSQL's
  [role-creation membership semantics](https://www.postgresql.org/docs/17/role-attributes.html).
- The local Redis ACL test initially asserted the wrong Celery payload shape;
  correcting the test to the actual protocol tuple confirmed transport/ACK and
  foreign-key denial. Compose validation initially lacked required passwords;
  it passed with temporary synthetic values. No real credentials were used.

## Three principal remaining risks

1. **Real AWS behavior is unverified.** Provider-schema/mock checks cannot establish
   IAM enforcement, EC2 AMI/SSM bootstrap, managed Redis IAM refresh/12-hour
   reconnect, target TLS/DNS, alarms, backup restore or Fargate shutdown recovery.
   The runbook lists explicit deployed acceptance tests; Phase 9 stays incomplete.
2. **Availability is deliberately limited.** One AZ/NAT/scanner/Redis node and one
   steady-state task per service have interruption domains and scanner/SSM latency.
   Local failure tests prove fencing/contracts, not an availability or throughput SLO.
3. **Operations and live integration remain manual.** GitHub environment protection,
   OAuth/App access, secret rotation, backup restore, destructive schema changes,
   spend notifications and retention require operator verification. Budget alerts
   are not spending caps; no actual cloud bill or production performance was measured.

These limits supplement the Phase 8 analyzer-quality/admission weaknesses; cloud
configuration does not resolve or conceal them. See the
[deployment runbook](../runbooks/aws-deployment.md), [cost model](../AWS_COSTS.md)
and [roadmap](../ROADMAP.md).
