"""Hosted evaluation mode: mocked transport only; refusal paths never reach a provider."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2 as httpx
import pytest
from pydantic import SecretStr

from shrike.adapters.analysis.memory import MemoryAnalysisStore
from shrike.adapters.llm.openai import OpenAIProvider
from shrike.application.review import ReviewEngine
from shrike.domain.ai_budget import PriceProfile
from shrike.evaluation import SCOPE, Case, NoStaticAnalyzer, evaluate, main

MODEL = "gpt-6-luna"


class MemoryLedger:
    def __init__(self) -> None:
        self.reserved: list[str] = []

    def reserve(self, call_id: str, amount: int, *args: Any, **kwargs: Any) -> bool:
        self.reserved.append(call_id)
        return False

    def settle(
        self, call_id: str, input_tokens: int | None, output_tokens: int | None
    ) -> int | None:
        return None if input_tokens is None or output_tokens is None else 120


def profile() -> PriceProfile:
    return PriceProfile(
        model=MODEL,
        source="https://developers.openai.com/api/docs/pricing",
        verified_at=datetime.now(UTC) - timedelta(minutes=1),
        expires_at=datetime.now(UTC) + timedelta(hours=1),
        input_usd_per_million="0.10",
        output_usd_per_million="0.50",
        byte_token_bound_approved=True,
    )


def cases() -> list[Case]:
    return [
        Case(
            id=f"case-{n}",
            before="",
            after=f"value_{n} = 10 / 0\n",
            labels=({"rule": "division-by-zero", "line": 1},),
            rationale="Literal denominator is zero and execution raises.",
        )
        for n in range(3)
    ]


def engine_factory(handle: Any, ledger: MemoryLedger) -> tuple[Any, OpenAIProvider]:
    provider = OpenAIProvider(
        MODEL, SecretStr("synthetic-key"), transport=httpx.MockTransport(handle)
    )

    def make() -> ReviewEngine:
        return ReviewEngine(
            NoStaticAnalyzer(),
            provider,
            MemoryAnalysisStore(SCOPE),
            pricing=profile(),
            ledger=ledger,
            live_enabled=True,
            model_allowlist=(MODEL,),
        )

    return make, provider


def model_reply(rule: str) -> httpx.Response:
    finding = {
        "category": "correctness",
        "severity": "high",
        "confidence": 0.9,
        "path": "demo.py",
        "line": 1,
        "problem": "Dividing by the literal zero always raises",
        "suggestion": "Use a nonzero denominator instead",
        "evidence": "10 / 0",
        "rule": rule,
    }
    text = json.dumps({"findings": [finding]})
    return httpx.Response(
        200,
        json={
            "model": MODEL,
            "status": "completed",
            "output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}],
            "usage": {"input_tokens": 900, "output_tokens": 60},
        },
    )


def test_free_form_model_rule_scores_by_location_and_reports_cost() -> None:
    ledger = MemoryLedger()
    make, provider = engine_factory(lambda request: model_reply("zero-denominator"), ledger)
    try:
        result = evaluate(cases(), NoStaticAnalyzer(), engine_factory=make, provider="openai")
    finally:
        provider.close()
    metrics = result["metrics"]
    assert metrics["true_positives"] == 0 and metrics["false_positives"] == 3
    assert metrics["location_precision"] == 1 and metrics["location_recall"] == 1
    assert metrics["model_findings"] == 3
    assert result["hosted_cost_usd"] == "0.000360" and result["stopped_reason"] is None
    assert len(set(ledger.reserved)) == 3


def test_hosted_refusal_stops_instead_of_scoring_static_only() -> None:
    ledger = MemoryLedger()
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        raise httpx.ReadTimeout("PRIVATE_SOURCE_SENTINEL")

    make, provider = engine_factory(handle, ledger)
    try:
        result = evaluate(cases(), NoStaticAnalyzer(), engine_factory=make, provider="openai")
    finally:
        provider.close()
    assert result["stopped_reason"] == "provider_timeout" and len(calls) == 1
    assert result["metrics"]["case_observations"] == 1
    assert "PRIVATE_SOURCE_SENTINEL" not in json.dumps(result)


def test_case_without_model_context_does_not_stop_hosted_run() -> None:
    ledger = MemoryLedger()
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return model_reply("zero-denominator")

    deleted = Case(
        id="deleted-only",
        before="value = 10 / 0\nvalue = 1\n",
        after="value = 1\n",
        labels=(),
        rationale="Deletion-only change; nothing new to send to the model.",
    )
    make, provider = engine_factory(handle, ledger)
    try:
        result = evaluate(
            [cases()[0], deleted, *cases()[1:]],
            NoStaticAnalyzer(),
            engine_factory=make,
            provider="openai",
        )
    finally:
        provider.close()
    assert result["stopped_reason"] is None
    assert result["metrics"]["case_observations"] == 4
    assert len(calls) == 3 and len(set(ledger.reserved)) == 3
    assert [row["status"] for row in result["cases"]].count("static_only") == 1


def test_hosted_evaluation_never_repeats() -> None:
    with pytest.raises(ValueError, match="never repeats"):
        evaluate(cases(), NoStaticAnalyzer(), 2, provider="openai")


def test_live_cli_refuses_without_explicit_opt_in(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    for name in ("AI_PROVIDER", "LLM_LIVE_ENABLED", "LLM_LIVE_EVAL_ENABLED"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        "sys.argv",
        [
            "evaluation",
            "--output",
            str(tmp_path / "out.json"),
            "--live",
            "--session",
            "00000000-0000-4000-8000-000000000000",
            "--max-requests",
            "1",
        ],
    )
    assert main() == 2
    assert json.loads(capsys.readouterr().out) == {"error": "live_evaluation_not_enabled"}
    assert not (tmp_path / "out.json").exists()
