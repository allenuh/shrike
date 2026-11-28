# Local quickstart

Run commands from a trusted Shrike checkout. Never install or execute dependencies
from a pull request being analyzed. Initial tool/package/image downloads require
registry access; subsequent mock tests need no GitHub, model or AWS account.
Preserve any existing `.env`: the backend does not load it, and Compose commands
below explicitly use the placeholder-only `.env.example` instead.

## 1. Explore the seeded dashboard (no Docker or Python)

Prerequisites: Node.js 22.12+ and npm (tested: 26.3.0/11.2.0). From the repository root:

PowerShell:

```powershell
npm ci --ignore-scripts --prefix apps/web
$env:NEXT_TELEMETRY_DISABLED = '1'
$env:SHRIKE_WEB_MODE = 'demo'
npm run dev --prefix apps/web
```

Bash/zsh:

```bash
npm ci --ignore-scripts --prefix apps/web
NEXT_TELEMETRY_DISABLED=1 SHRIKE_WEB_MODE=demo npm run dev --prefix apps/web
```

Open [127.0.0.1:3000](http://127.0.0.1:3000), then follow [DEMO.md](DEMO.md).
Stop with Ctrl+C. Demo mode serves fixed, invented fixtures from the Next.js server;
it contacts neither the backend nor GitHub. GitHub locations are shown as demo
locations rather than broken external links. Policy controls are read-only; only
table density is saved locally. An illustrative Semgrep label does not mean the
analyzer exists. For a production-mode local build, run `npm run build --prefix
apps/web`, then `npm run start --prefix apps/web` with those same demo settings.

## 2. Run the backend and mock pipeline tests

Prerequisites: Python 3.12 (checkout pin 3.12.6), uv 0.13.7, a running Docker Linux
engine and the installed frontend tools above. Confirm the engine, not just the CLI:

```powershell
docker info --format '{{.OSType}} {{.ServerVersion}}'
uv --cache-dir .cache/uv sync --locked --all-packages --all-extras
```

Download the checked-in digest-pinned test images once. PowerShell:

```powershell
Get-ChildItem infra/docker/*-image.txt | ForEach-Object { docker pull (Get-Content -Raw $_.FullName).Trim() }
```

Bash/zsh:

```bash
for file in infra/docker/*-image.txt; do docker pull "$(cat "$file")"; done
```

Run the real local queue/scanner workflow with fake GitHub and mock AI:

```powershell
uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/test_backend.py tests/integration/test_celery_pipeline.py -q
```

This starts disposable PostgreSQL/Redis, migrates a random database, sends
signed synthetic webhooks, runs actual Celery and isolated Ruff, persists findings
and invokes the independent publisher against a fake GitHub adapter. Duplicate
events and lost broker data are exercised. It is not a live GitHub demonstration.
No Docker socket is mounted in application containers. Tests remove their own
containers/databases; they do not reset your development data.

All backend tests: `uv --cache-dir .cache/uv run --locked --offline --no-sync python
scripts/test_backend.py -q`. Docker-free unit tests: replace the final command with
`pytest tests/unit -q`. [EVALUATION.md](EVALUATION.md) details the verification lanes.

## 3. Optional persistent seeded API

This is a separate, scoped bearer-authenticated API demonstration. Its older
database seed differs from the dashboard fixtures. **The demo dashboard does not
read this database.** Connecting the web dashboard to a real backend uses the
separately configured server-owned GitHub OAuth flow, never a browser bearer token.

In a fresh PowerShell session on a new local Compose volume:

```powershell
$env:SHRIKE_LOCAL_DB_PASSWORD = [Guid]::NewGuid().ToString('N')
$env:DEV_AUTH_TOKEN = [Guid]::NewGuid().ToString('N')
$env:APP_ENV = 'development'
$env:GITHUB_MODE = 'disabled'
$env:GITHUB_WEBHOOKS_ENABLED = 'false'
$env:GITHUB_USER_AUTH_ENABLED = 'false'
$env:AI_PROVIDER = 'mock'
$env:LLM_LIVE_ENABLED = 'false'
$env:SHRIKE_OTEL_ENABLED = 'false'
$env:ENABLE_DEV_AUTH = 'true'
$env:DEV_REPOSITORY_GRANTS = '710001:810001'
$env:DATABASE_URL = 'postgresql+psycopg://shrike:{0}@127.0.0.1:55432/shrike_demo' -f $env:SHRIKE_LOCAL_DB_PASSWORD
docker compose --env-file .env.example up -d --wait postgres
uv --cache-dir .cache/uv run --locked --offline --no-sync alembic upgrade head
uv --cache-dir .cache/uv run --locked --offline --no-sync alembic check
uv --cache-dir .cache/uv run --locked --offline --no-sync python -m shrike_api.seed --confirm-development
uv --cache-dir .cache/uv run --locked --offline --no-sync python -m shrike_api.seed --confirm-development
uv --cache-dir .cache/uv run --locked --offline --no-sync uvicorn shrike_api.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Expected seed messages: `Synthetic demo data inserted`, then `Synthetic demo data
already present`. Health endpoints: `/health/live`, `/health/ready`; current schema
is `0007_dashboard`. Protected routes return 401 without the generated bearer token.
`GET /v1/repositories` with that token returns one authorized synthetic repository.
Do not print tokens or put them in URLs. See [backend-local.md](runbooks/backend-local.md)
for safe requests/filtering, and [dashboard-local.md](runbooks/dashboard-local.md)
for the separate unperformed live OAuth setup. On POSIX, the same steps use
`export NAME=value`; generate local secrets with Python's `secrets` module and keep
values in the shell/secret store, not terminal output or committed files.

## Verification and cleanup

For browser tests, Windows defaults to installed Edge. On Linux install Chromium
once in `apps/web`: `npx --no-install playwright install --with-deps chromium`.
Browser downloads happen during setup, not during test execution. Then:

```powershell
uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/verify.py --frontend --benchmarks --output-dir .cache/my-new-checks
```

Choose a new output directory. The command records only executed results in
`checks.json` and stops on failure. Existing production/development URLs are removed
from its test environment. CI runs the same command on GitHub; the first hosted run passed on 2026-11-28
(recorded in [ROADMAP.md](ROADMAP.md), "Hosted CI").

Stop the API/UI with Ctrl+C. `docker compose --env-file .env.example stop postgres`
stops the local database and retains its named volume. On restart **reuse the
original password**; changing a variable does not rotate a PostgreSQL password.
Do not run `down --volumes` against a project containing wanted data. The test
runner already cleans up its uniquely named temporary resources.

Troubleshooting: start Docker Desktop if the Linux pipe/socket is unavailable;
free ports 3000/3100/8000/55432 or consistently override documented ports; run
`alembic upgrade head` before readiness checks; install the selected test browser
before E2E; stop an existing 3100 server before tests; do not run two Next builds
simultaneously. Native Windows worker threads are development-only; actual Linux
prefork/deployed recovery remains an unverified operating gate. Cloud procedures
and cost-bearing teardown are in the [AWS runbook](runbooks/aws-deployment.md).
