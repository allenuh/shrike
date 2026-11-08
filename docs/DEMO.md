# Three-minute product walkthrough

Start the [credential-free dashboard](QUICKSTART.md#1-explore-the-seeded-dashboard-no-docker-or-python).
The fixed snapshot is **2026-11-07 15:00 UTC**: 3 invented repositories and 18 reviews.
These cards, explanations, snippets, states and timings are illustrative UI fixtures,
not outputs of a real model, live repository or benchmark. Semgrep is not implemented.

1. **Overview** (`/`): inspect recent reviews, finding totals, terminal success/failure
   rates and mean completed processing time. Change the 7/30/90-day window. These
   invented dashboard numbers must not be quoted as evaluation results.
2. **Repositories → Browse reviews**: open `payments-api` to demonstrate scoped
   navigation. In **Reviews** (`/reviews`), filter by state/repository/PR and use
   **Next page** / **First page**. Filter changes clear the cursor.
3. **Pull request #248**: open the first completed review. Findings are grouped
   by file with severity, provenance, an evidence excerpt and suggested action.
   Filter to `high` to isolate the query example. Read the partial-coverage and
   illustrative-seed notices. Demo locations have no outbound GitHub link.
4. **Settings**: policy/publishing are read-only. Change table density and save;
   reload to verify browser-local persistence. Blocked storage reports failure.
   No setting can enable paid AI, comments, code changes or reruns.
5. **System status**: refresh the synthetic snapshot. Active leases are ownership
   evidence, not worker liveness. Worker heartbeat and Redis reachability remain
   explicitly unavailable in this product page. Try the same routes on mobile.

![Seeded overview, invented metrics](assets/dashboard-demo.png)

![Illustrative finding detail with an explicit seed notice](assets/review-demo.png)

<details>
<summary>Mobile finding view (390px)</summary>

![The same illustrative review on mobile](assets/review-demo-mobile.png)

</details>

## A real execution over synthetic code

The CLI example below actually runs the checked-in synthetic snapshot through
isolated Ruff and the deterministic mock. It is separate from the invented UI seed:

```powershell
$env:AI_PROVIDER = 'mock'
$env:LLM_LIVE_ENABLED = 'false'
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
uv --cache-dir .cache/uv run --locked --offline --no-sync python -m shrike.review_cli analyze --snapshot tests/fixtures/analysis/snapshot.json --report .cache/my-new-demo-review.json
```

Use a fresh output filename. The fixture adds `value = 10 / 0` to `demo.py` at line 1.
Executed 2026-11-08: status `completed`, one selected Python file/changed line,
one validated `division-by-zero` correctness finding, high severity, confidence 0.99,
provenance `mock`, estimated model cost `$0.000000`. The explanation was
“Division by literal zero raises ZeroDivisionError”; the suggestion was to use a
nonzero denominator or reject the invalid operation. This is deterministic lexical
behavior, not model reasoning, and the input is never executed. Nothing was posted
to GitHub. The [mocked end-to-end test](QUICKSTART.md#2-run-the-backend-and-mock-pipeline-tests)
additionally exercises persistence, transport and independent fake publication.

## Reproduce the screenshots

With frontend dependencies and the configured test browser already installed:

```powershell
$env:NEXT_TELEMETRY_DISABLED = '1'
npm run build --prefix apps/web
npm run demo:screenshots --prefix apps/web
```

The capture script starts its own loopback production server on a random port,
forces demo mode, verifies the demo session, blocks browser requests outside that
server, uses a fresh browser context, captures three images and stops its own
process. Do not run another build/capture concurrently. Only these requested public
portfolio screenshots are checked in; raw reports/traces remain ignored. All
images must be visually inspected after regeneration. No private code, real account,
provider credential or real GitHub feedback appears in these captures.
