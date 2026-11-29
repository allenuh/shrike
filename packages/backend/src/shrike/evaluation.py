"""Labeled evaluation. Fixture source is data and is never executed.

Mock by default and offline. A hosted run (ADR 0009) needs explicit live evaluation opt-in, a
session identity and a request count inside the ledger's persistent evaluation ceiling.
"""

import argparse
import difflib
import hashlib
import json
import math
import os
import platform
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from importlib.metadata import version
from pathlib import Path
from typing import Any
from uuid import UUID

from pydantic import Field, TypeAdapter, model_validator

from shrike.adapters.analysis.memory import MemoryAnalysisStore
from shrike.adapters.analysis.ruff import RuffAnalyzer
from shrike.adapters.llm.mock import MockProvider
from shrike.application.review import ReviewEngine
from shrike.domain.access import ReadScope, RepositoryGrant
from shrike.domain.review import (
    Candidate,
    Report,
    ReviewError,
    ReviewInput,
    SelectedFile,
    SourceFile,
    StrictModel,
    safe_path,
)
from shrike.ports.review import Analyzer

SCOPE = ReadScope((RepositoryGrant(710001, 810001),))


class NoStaticAnalyzer:
    """Ablation: measure the model path alone, without Ruff."""

    version = "none"

    def analyze(self, file: SelectedFile) -> tuple[Candidate, ...]:
        return ()


class Label(StrictModel):
    rule: str = Field(min_length=1, max_length=80)
    line: int = Field(gt=0, le=1000000)


class Baseline(StrictModel):
    dataset_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    min_precision: float = Field(ge=0, le=1)
    min_recall: float = Field(ge=0, le=1)
    max_clean_case_false_positive_rate: float = Field(ge=0, le=1)

    def accepts(self, result: dict[str, Any]) -> bool:
        metrics = result["metrics"]
        return bool(
            result["dataset_sha256"] == self.dataset_sha256
            and metrics["precision"] is not None
            and metrics["precision"] >= self.min_precision
            and metrics["recall"] is not None
            and metrics["recall"] >= self.min_recall
            and metrics["clean_case_false_positive_rate"] is not None
            and metrics["clean_case_false_positive_rate"] <= self.max_clean_case_false_positive_rate
        )


class Case(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9-]{1,80}$")
    before: str = Field(max_length=204800, repr=False)
    after: str = Field(max_length=204800, repr=False)
    labels: tuple[Label, ...] = Field(max_length=100)
    rationale: str = Field(min_length=10, max_length=1000)
    path: str = "demo.py"

    @model_validator(mode="after")
    def valid_labels(self) -> "Case":
        safe_path(self.path)
        locations = [(label.rule, label.line) for label in self.labels]
        if len(set(locations)) != len(locations):
            raise ValueError("Duplicate labels")
        if any(label.line > len(self.after.splitlines()) for label in self.labels):
            raise ValueError("Label outside head file")
        return self

    def snapshot(self) -> ReviewInput:
        diff = f"diff --git a/{self.path} b/{self.path}\n" + "".join(
            difflib.unified_diff(
                self.before.splitlines(keepends=True),
                self.after.splitlines(keepends=True),
                fromfile=f"a/{self.path}",
                tofile=f"b/{self.path}",
            )
        )
        return ReviewInput(
            installation_id=710001,
            repository_id=810001,
            base_sha="a" * 40,
            head_sha="b" * 40,
            diff=diff,
            files=(SourceFile(path=self.path, content=self.after),),
            private=False,
        )


def percentile(values: list[float], quantile: float) -> float | None:
    """Nearest-rank percentile; no interpolation or invented observations."""
    if not 0 < quantile <= 1:
        raise ValueError("Quantile must be in (0, 1]")
    return sorted(values)[math.ceil(len(values) * quantile) - 1] if values else None


def environment() -> dict[str, Any]:
    return {
        "os": platform.system(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "logical_cpus": os.cpu_count(),
        "tool_versions": {
            name: version(name)
            for name in (
                "fastapi",
                "uvicorn",
                "SQLAlchemy",
                "psycopg",
                "redis",
                "celery",
                "httpx2",
                "ruff",
            )
        },
    }


def dataset_digest(raw: bytes) -> str:
    canonical = json.dumps(
        json.loads(raw), sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()


def score(case: Case, report: Report) -> dict[str, Any]:
    expected = {(case.path, label.rule, label.line) for label in case.labels}
    remaining = set(expected)
    # Rule-agnostic view: hosted models name issues freely, so also score exact path/line.
    locations = {(case.path, label.line) for label in case.labels}
    predicted = {(finding.path, finding.line) for finding in report.findings}
    tp = fp = location_errors = 0
    for finding in report.findings:
        identity = (finding.path, finding.rule, finding.line)
        if identity in remaining:
            tp += 1
            remaining.remove(identity)
        else:
            fp += 1
            location_errors += int(
                any(path == finding.path and rule == finding.rule for path, rule, _ in expected)
                and identity not in expected
            )
    return {
        "case_id": case.id,
        "labels": len(expected),
        "predictions": len(report.findings),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": len(remaining),
        "location_errors": location_errors,
        "location_true_positives": len(locations & predicted),
        "location_false_positives": len(predicted - locations),
        "location_false_negatives": len(locations - predicted),
        "model_findings": sum(
            any(name != "ruff" for name in finding.analyzers) for finding in report.findings
        ),
        "clean": not expected,
        "status": report.status,
        "reason": report.reason,
        "rejected_findings": report.rejected_findings,
        "latency_ms": report.latency_ms,
        "input_token_upper_bound": report.input_token_estimate,
        "estimated_model_cost_usd": report.estimated_cost_usd,
    }


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    tp, fp, fn = (
        sum(row[key] for row in rows)
        for key in ("true_positives", "false_positives", "false_negatives")
    )
    clean = [row for row in rows if row["clean"]]
    ltp, lfp, lfn = (
        sum(row.get(key, 0) for row in rows)
        for key in (
            "location_true_positives",
            "location_false_positives",
            "location_false_negatives",
        )
    )
    return {
        "case_observations": len(rows),
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else None,
        "clean_cases": len(clean),
        "clean_cases_with_findings": sum(row["predictions"] > 0 for row in clean),
        "clean_case_false_positive_rate": (
            sum(row["predictions"] > 0 for row in clean) / len(clean) if clean else None
        ),
        "location_errors": sum(row["location_errors"] for row in rows),
        "location_precision": ltp / (ltp + lfp) if ltp + lfp else None,
        "location_recall": ltp / (ltp + lfn) if ltp + lfn else None,
        "model_findings": sum(row.get("model_findings", 0) for row in rows),
        "latency_p50_ms": percentile([row["latency_ms"] for row in rows], 0.5),
        "latency_p95_ms": percentile([row["latency_ms"] for row in rows], 0.95),
    }


# The engine correctly sends nothing to the model (for example a deletion-only change), so the
# case is scored as-is and the hosted run continues. Every other static-only reason stops it.
NO_MODEL_CALL_NEEDED = frozenset({"no_eligible_context"})


def evaluate(
    cases: list[Case],
    analyzer: Analyzer,
    repeats: int = 1,
    *,
    engine_factory: Callable[[], ReviewEngine] | None = None,
    provider: str = "mock",
) -> dict[str, Any]:
    if not 1 <= repeats <= 5 or not 1 <= len(cases) <= 100:
        raise ValueError("Evaluation bounds exceeded")
    if provider != "mock" and repeats != 1:
        raise ValueError("Hosted evaluation never repeats a paid call identity")
    if len({case.id for case in cases}) != len(cases):
        raise ValueError("Duplicate case identity")

    def mock_engine() -> ReviewEngine:
        # Never consult ambient provider settings/keys or reuse an earlier case's cache.
        return ReviewEngine(analyzer, MockProvider(), MemoryAnalysisStore(SCOPE))

    make = engine_factory or mock_engine
    rows = []
    stopped: str | None = None
    reported = 0
    started = time.monotonic()
    for repeat in range(repeats):
        for case in cases:
            report = make().analyze(case.snapshot())
            if report.provider != provider or report.cache_hit:
                raise ValueError("Evaluation must use a cold engine for the selected provider")
            rows.append({**score(case, report), "repeat": repeat + 1})
            if report.reported_usage_cost_usd is not None:
                reported += int(Decimal(report.reported_usage_cost_usd) * 1000000)
            if (
                provider != "mock"
                and report.status == "static_only"
                and report.reason not in NO_MODEL_CALL_NEEDED
            ):
                # Budget, ledger, pricing or provider refusal: stop instead of scoring Ruff alone.
                stopped = report.reason or "hosted_unavailable"
                break
        if stopped:
            break
    return {
        "schema_version": 1,
        "kind": "shrike-labeled-evaluation",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "environment": environment(),
        "provider": provider,
        "analyzer": analyzer.version,
        "cache": "cold per case",
        "repeats": repeats,
        "duration_seconds": time.monotonic() - started,
        "metrics": aggregate(rows),
        "estimated_model_cost_usd": "0.000000" if provider == "mock" else None,
        "hosted_cost_usd": None if provider == "mock" else format(reported / 1000000, ".6f"),
        "infrastructure_cost_usd": None,
        "stopped_reason": stopped,
        "cases": rows,
    }


def write_result(path: Path, result: dict[str, Any]) -> None:
    # New files only: preserve previous runs, and do not accidentally clobber secrets.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Shrike bounded labeled evaluation; mock default")
    parser.add_argument(
        "--dataset", type=Path, default=Path("tests/fixtures/evaluation/cases.json")
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, choices=range(1, 6), default=1)
    parser.add_argument("--check-baseline", type=Path)
    parser.add_argument("--analyzer", choices=("ruff", "none"), default="ruff")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Hosted run through the guarded provider and ledger (costs money)",
    )
    parser.add_argument("--session", type=UUID)
    parser.add_argument("--max-requests", type=int)
    args = parser.parse_args()
    database: Any = None
    hosted: Any = None
    try:
        with args.dataset.open("rb") as handle:
            raw = handle.read(2097153)
        if len(raw) > 2097152:
            raise ValueError("Dataset too large")
        cases = TypeAdapter(list[Case]).validate_json(raw)
        analyzer: Analyzer = RuffAnalyzer() if args.analyzer == "ruff" else NoStaticAnalyzer()
        if args.live:
            from shrike.adapters.persistence.analysis import SqlSpendingLedger
            from shrike.adapters.persistence.database import Database
            from shrike.analysis_config import AnalysisSettings
            from shrike.config import Settings
            from shrike.hosted import load_pricing, open_provider

            config = AnalysisSettings()
            if (
                config.provider != "openai"
                or not config.live_enabled
                or not config.live_eval_enabled
                or config.model not in config.model_allowlist()
                or args.session is None
                or args.max_requests is None
                or not 1 <= args.max_requests <= config.live_eval_max
                or args.repeats != 1
            ):
                raise ReviewError("live_evaluation_not_enabled")
            pricing = load_pricing(config)
            database = Database(Settings().database_url.get_secret_value())
            ledger = SqlSpendingLedger(
                database, evaluation_session=str(args.session), evaluation_limit=args.max_requests
            )
            hosted = open_provider(config)
            cases = cases[: args.max_requests]

            def hosted_engine() -> ReviewEngine:
                return ReviewEngine(
                    analyzer,
                    hosted,
                    MemoryAnalysisStore(SCOPE),
                    config.limits(),
                    ledger=ledger,
                    pricing=pricing,
                    live_enabled=True,
                    allow_private=config.allow_private,
                    model_allowlist=config.model_allowlist(),
                )

            result = evaluate(cases, analyzer, 1, engine_factory=hosted_engine, provider="openai")
            result["model"] = config.model
            result["pricing_verified_at"] = pricing.verified_at.isoformat()
        else:
            result = evaluate(cases, analyzer, args.repeats)
        result["dataset_sha256"] = dataset_digest(raw)
        accepted = True
        if args.check_baseline:
            baseline = Baseline.model_validate_json(args.check_baseline.read_bytes())
            accepted = baseline.accepts(result)
            result["baseline_passed"] = accepted
        write_result(args.output, result)
        print(json.dumps(result["metrics"], allow_nan=False))
        # Measurement, not a claim of perfect quality. Regression gates are separate tests.
        return 0 if accepted else 1
    except Exception as error:
        code = error.code if isinstance(error, ReviewError) else "evaluation_failed"
        print(json.dumps({"error": code}))
        return 2
    finally:
        if hosted is not None:
            hosted.close()
        if database is not None:
            database.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
