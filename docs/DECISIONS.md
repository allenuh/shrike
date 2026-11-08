# Engineering decisions worth discussing

These are implemented choices and their costs. The dated [ADRs](adr) preserve the
original phase scopes; the current architecture and roadmap supersede older
“not implemented yet” statements. No architecture rewrite was needed for this phase.

| Decision                                                 | Benefit                                                                                          | Tradeoff / evidence                                                                                                                                          |
| -------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Modular backend + process-specific API/dispatcher/worker | One domain model and migration history; typed ports keep transports replaceable                  | Processes share the database and require coordinated schema compatibility; inspect `packages/backend` and `services`                                         |
| PostgreSQL inbox/outbox, Redis as transport              | Durable acceptance survives broker outage; ID-only messages can be redelivered                   | At-least-once delivery needs leases, generations, attempt accounting and stale-result checks; `test_dispatch.py`, `test_execution.py`, `test_worker_kill.py` |
| Exact base/head/policy identity                          | Deduplicates unchanged reviews and prevents stale workers publishing current feedback            | More canonical GitHub reads and explicit cancellation; fork PRs remain unsupported                                                                           |
| Isolated Ruff + deterministic mock                       | Reproducible offline tests without executing repository code or spending on models               | Narrow rule coverage, known data-flow misses and reachability false positives; no general AI intelligence or implemented Semgrep claim                       |
| Strict evidence/changed-line validation                  | Findings cannot invent paths/lines/evidence; malformed/low-confidence output is rejected         | Evidence is not proof of reachability or correctness; independent labels still find false positives                                                          |
| Publication separate from analysis                       | No worker write credentials; explicit quality/permission/opt-in gates                            | Operator action required; GitHub has no atomic head-check-and-publish. Ambiguous writes block reposting until reconciled                                     |
| Server-owned OAuth and repository authorization          | Opaque HttpOnly sessions, encrypted tokens and authorization on every resource/aggregate         | GitHub outages block live reads; no membership cache/refresh-token subsystem. Mock tests do not prove live App setup                                         |
| Display fixtures separate from pipeline tests            | Recruiters can explore the UI without accounts/backend setup                                     | UI data is invented, never benchmark/engine output; the backend seed is a distinct dataset                                                                   |
| Fail-closed standalone hosted adapter                    | Conservative atomic reservations preserve cumulative spending across restarts                    | Verified pricing/token bounds, egress consent and live opt-ins required; uncertain usage stays reserved. Queued AI stays mock-only                           |
| Optional private AWS + EC2 scanner                       | Fargate hosts application configuration while EC2 preserves the network-disabled Docker analyzer | Single-AZ/NAT/scanner failure domains, patching and SSM latency; configuration is tested, resources are not deployed                                         |
| Content-free manual OpenTelemetry                        | Allowlisted correlation/low-cardinality metrics without URLs, source or credentials              | Less diagnostic detail; actual CloudWatch/X-Ray/alarms require deployment verification                                                                       |

The hardest boundary is **uncertainty**: stale generations cannot commit,
inaccessible repositories cannot be reached through a filter, unpriced model
requests cannot spend, and uncertain GitHub writes cannot be blindly repeated.
Those paths have mocked/database failure tests.

Priority follow-ups: admission-wait scheduling separate from execution attempts,
independently reviewed security/reachability coverage and a holdout corpus,
retention/backup restore, and separately approved live/deployed acceptance.
See [the handoff](HANDOFF.md) and [roadmap](ROADMAP.md).
