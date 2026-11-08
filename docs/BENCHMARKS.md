# Evaluation at a glance

There are three different forms of evidence: **invented dashboard display data**,
**executed static/mock quality tests**, and **bounded local performance tests**.
They are not interchangeable. No real-model or deployed AWS measurement exists.

## Repeatable quality evaluation

The versioned corpus contains 32 synthetic Python changes: 15 flawed changes with
16 independently assigned issue labels, 17 clean changes and reviewed rationales.
Inputs are data, never executed. Each case starts a cold cache and runs pinned
isolated Ruff plus deterministic mock AI. Match predictions one-to-one on rule,
path and exact one-based added line. Extras/duplicates are false positives; a
wrong line is both a false positive and a missed label. Percentiles use nearest
rank; undefined denominators are null. Corpus hashes/regression floors prevent
silent label changes. Full details: [EVALUATION.md](EVALUATION.md).

| Recorded result               | Phase 8 final, 2026-11-07 | Portfolio repeat A, 2026-11-08 | Portfolio final B, 2026-11-08 |
| ----------------------------- | ------------------------- | ------------------------------ | ----------------------------- |
| TP / FP / FN                  | 14 / 2 / 2                | 14 / 2 / 2                     | 14 / 2 / 2                    |
| Precision / recall / F1       | 0.875 / 0.875 / 0.875     | 0.875 / 0.875 / 0.875          | 0.875 / 0.875 / 0.875         |
| Clean changes with findings   | 2/17 (11.76%)             | 2/17 (11.76%)                  | 2/17 (11.76%)                 |
| Wrong-line predictions        | 0                         | 0                              | 0                             |
| Cold engine latency p50 / p95 | 469 / 532 ms              | 484 / 515 ms                   | 484 / 531 ms                  |
| Mock model cost               | $0.000000                 | $0.000000                      | $0.000000                     |

Latency includes scanner startup/execution and mock work, excluding dataset load.
Zero model cost does not imply zero machine/infrastructure cost; those costs are
unpriced/null in reports. A small curated corpus has no population confidence
interval or broad security-recall claim. Missing security/data-flow issues and
unreachable-code false positives remain in the labels rather than being hidden.

## Bounded HTTP and queue experiments

The recorded runs used Windows x64/Python 3.12.6, 12 logical CPUs, Docker Linux
engine 29.9.2, warm pinned images, ephemeral PostgreSQL/Redis and no external
GitHub/OAuth/model latency. See [PERFORMANCE.md](PERFORMANCE.md) for fixtures,
denominators, failures, hardware and exact settings.

| Workload                            | Phase 8 final, 2026-11-07                                   | Portfolio repeat A, 2026-11-08                              | Portfolio final B, 2026-11-08                               |
| ----------------------------------- | ----------------------------------------------------------- | ----------------------------------------------------------- | ----------------------------------------------------------- |
| HTTP: 120 requests, 8 threads       | 0 mismatches; 427.05 requests/s; accepted-webhook p95 47 ms | 0 mismatches; 384.62 requests/s; accepted-webhook p95 47 ms | 0 mismatches; 427.05 requests/s; accepted-webhook p95 62 ms |
| Queue: 10 jobs, 2 threads, 6000 RPM | 10 completed; 13 attempts; end-to-end p95 13.799 s          | 10 completed; 13 attempts; end-to-end p95 13.763 s          | 10 completed; 10 attempts; end-to-end p95 8.955 s           |
| Queue: 10 jobs, 2 threads, 60 RPM   | 9 completed/1 throttled failure; 18 attempts; p95 17.740 s  | 9 completed/1 throttled failure; 17 attempts; p95 17.030 s  | 9 completed/1 throttled failure; 17 attempts; p95 16.962 s  |

HTTP is a subsecond loopback closed-loop burst with 20 requests per scenario
(new/duplicate/malformed/bad-signature webhook and authorized/unauthorized reads),
not sustained unique-review throughput. Queue inputs are ten independent
repositories with one 15-byte file each. The capacity run accelerates provider
admission to 6000 RPM; both workloads use a one-second test retry base instead of
production's five seconds. They retain a 180-second attempt deadline and three
lifetime attempts. End-to-end latency includes queueing/retries; p95 includes all
ten terminal jobs, including failures. Peak observed attempt concurrency was two.

The contention failure exposes admission consuming execution attempts. Do not
increase limits/reset counters to make it disappear. Threads do not prove Linux
Celery prefork kill behavior. Ten tiny jobs provide neither saturation/soak
evidence, percentile confidence bounds nor a production SLA. The repeated run is
reported separately, not averaged into a stronger claim.

## Reproduce

After [tool/image setup](QUICKSTART.md), use new output names:

```powershell
uv --cache-dir .cache/uv run --locked --offline --no-sync python -m shrike.evaluation --output .cache/my-quality.json --check-baseline tests/fixtures/evaluation/baseline.json
uv --cache-dir .cache/uv run --locked --offline --no-sync python scripts/benchmark.py --output-dir .cache/my-load
```

JSON records methodology/environment/counts/cost distinctions without raw source,
prompts or credentials. Portfolio results are under `.cache/portfolio/verified`
(ignored); a committed audit note records the measured facts. The **three priority
weaknesses** are missed security/data-flow issues, reachability false positives,
and throttling exhausting valid jobs. No hosted evaluation was run.
