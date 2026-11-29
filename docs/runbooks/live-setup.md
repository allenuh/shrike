# Live setup: from a real pull request to a real Shrike review

This is the operator checklist for running Shrike end to end against real GitHub and a
real model ([ADR 0009](../adr/0009-queued-hosted-review.md)). Sections 0–3 and smoke
test steps 1–4 were performed on 2026-11-29, first with the mock AI and then with
`gpt-6-luna`; see "Live verification" in [ROADMAP.md](../ROADMAP.md). Live evaluation
(section 5) and a dashboard sign-in and sign-out (part of step 5) were performed the
same day. The repository-scoping checks in step 5 are not recorded yet.
Everything here creates accounts, uses secrets, exposes a local port
or spends money. Only the operator should do it. Use a throwaway test repository with
invented code. The detailed runbooks linked below remain the source of truth for each
step.

Expected cost: a cheap model reviewing a small PR costs a fraction of a cent. The ledger
hard stop is $9.00 cumulative, with $0.02 per review.

## 0. Secrets hygiene (do first)

- Move any App private key (`*.pem`) **out of the repository folder**, for example to
  `$HOME\.shrike\`. Restrict it to your user. It's gitignored, but the runbooks require
  it to live outside the checkout.
- Keep the webhook secret, OAuth client secret, Fernet key and OpenAI key in a password
  manager. Set them as shell environment variables per session. Never put them in a
  tracked file, a screenshot or chat.

## 1. GitHub App (GitHub UI, your account)

Follow [github-app-manual.md](github-app-manual.md) §2 and
[github-publication.md](github-publication.md).

- Permissions: Metadata read, Contents read, **Pull requests read and write**. Nothing else.
- Subscribe to **Pull request** events. Set a 32+ character webhook secret.
- For dashboard login, set the callback URL to
  `http://127.0.0.1:3000/api/backend/auth/github/callback` and generate a client secret.
- Install the App on **one** test repository only. Note the installation ID and
  repository ID. You need them for `GITHUB_PUBLISH_REPOSITORY_GRANTS`.

## 2. OpenAI (OpenAI dashboard, your account)

- Create a **project** API key and set a project **monthly budget limit** (for example $5).
  This is an independent stop outside Shrike.
- Pick a current low-cost model. Copy its input and output prices from
  <https://developers.openai.com/api/docs/pricing> into a copy of
  [`openai-price-profile.example.json`](../openai-price-profile.example.json) stored
  outside the checkout. Set `verified_at` to now and `expires_at` to at most 24 hours
  later. Set `byte_token_bound_approved` to `true` only after you've confirmed that the
  model's tokenizer can't exceed one token per byte for the serialized input. Re-verify
  the profile each day you run.
- Initialize the ledger once, recording any spend you already have outside Shrike:
  `python -m shrike.review_cli budget-init --prior-spend-usd <amount> --confirm-reconciled`.

## 3. Local services

Follow [async-processing.md](async-processing.md) to start PostgreSQL and Redis with
Compose and to migrate. Then run each process in its own terminal, with the same
environment in every one. On Windows, [`scripts/live_env.example.ps1`](../../scripts/live_env.example.ps1)
sets the variables below, prompts for each secret without writing it to disk, refuses
short or reused secrets, and provides `Start-ShrikeWindow` to open each process with the
same environment. Copy it outside the checkout before filling it in. Set
`$EnableDashboard = $true` to also prompt for the App client secret and the dashboard
Fernet key (`New-ShrikeFernetKey` generates one). Only the API needs those. Start the
web server from a terminal that has not loaded the helper.

| Process | Command (prefix `uv --cache-dir .cache/uv run --locked`) |
| --- | --- |
| API (webhooks) | `uvicorn shrike_api.main:create_app --factory --host 127.0.0.1 --port 8001 --no-access-log` |
| Tunnel | `cloudflared tunnel --url http://127.0.0.1:8001`, then set the App webhook URL to `<origin>/webhooks/github` |
| Dispatcher | `python -m shrike_worker.queue dispatch --watch` |
| Review worker | `python -m shrike_worker.queue worker` (Linux/WSL) or `worker --development-threads` with `APP_ENV=development` on Windows |
| Dashboard | see [dashboard-local.md](dashboard-local.md), "Authenticated live configuration" |

The queue worker consumes both ingestion and review messages, so the standalone
`shrike_worker.ingest` process isn't needed in this setup.

Variables that turn on the live path. Everything else is in `.env.example`:

```text
GITHUB_MODE=live
GITHUB_WEBHOOKS_ENABLED=true
GITHUB_PUBLISHING_ENABLED=true
GITHUB_AUTO_PUBLISH_ENABLED=true
GITHUB_PUBLISH_REPOSITORY_GRANTS=<installation-id>:<repository-id>
AI_PROVIDER=openai
AI_QUEUED_HOSTED_ENABLED=true
LLM_LIVE_ENABLED=true
LLM_OPENAI_MODEL=<model>
LLM_MODEL_ALLOWLIST=<same model>
LLM_PRICING_PROFILE_PATH=<path outside checkout>
LLM_API_KEY=<from your password manager>
LLM_ALLOW_PRIVATE_CODE=<true only if the test repository is private>
REVIEW_MAX_CONCURRENCY=1
```

## 4. Smoke test (real repository mutation, done by you)

1. On a branch in the test repository, add a Python file with a planted defect, for
   example a mutable default argument or a literal `/ 0`. Open a PR.
2. Expected: the webhook returns 202, a job reaches `completed` with `provider=openai`,
   and an advisory **COMMENT** review appears on the PR within a minute or two.
3. Check `python -m shrike.review_cli budget-status`. Exposure should match the
   OpenAI usage page within rounding.
4. Push a second commit and confirm that the older revision isn't re-posted.
5. Sign in to the dashboard with GitHub and confirm the review is visible only for the
   granted repository.

If a request timed out, `budget-status` lists an `uncertain` call. Hosted review then
stops (Ruff-only results) until you check the real usage and run
`budget-reconcile --call-id <id> --input-tokens <n> --output-tokens <n> --confirm-reconciled`.

## 5. Optional real-model evaluation (costs money, at most 32 requests per session)

With `LLM_LIVE_EVAL_ENABLED=true` and `LLM_LIVE_EVAL_MAX_REQUESTS=32`, run the labeled
corpus through the guarded path with a new session UUID each time:

```text
python -m shrike.evaluation --live --session <new-uuid> --max-requests 32 --analyzer none --output .cache/live-eval/<new-file>.json
```

`--analyzer none` measures the model alone, and `ruff` measures the combination. Both
strict rule+line and rule-agnostic location metrics are reported, along with reported
cost. The ledger enforces the per-session ceiling (`LIVE_EVAL_REQUEST_CEILING`, 32, the
corpus size), and the ledger's cumulative thresholds still apply. At about $0.00025 per
case, a full session costs roughly $0.01.

## 6. Record evidence honestly

Record the date, model, commands and observed results in [ROADMAP.md](../ROADMAP.md)
under "Live verification". Include anything that failed. Take screenshots only of the
synthetic test repository. Stop the tunnel when you are done.
