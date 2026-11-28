"""ADR 0009: guarded hosted provider in the automatic queue and worker auto-publication.

Every provider response comes from an in-process mock transport; no network or key is used.
"""

import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx2 as httpx
import pytest
from fakes import PublishingGitHub
from pydantic import SecretStr
from sqlalchemy import func, select
from test_execution import NoopAnalyzer, prepare

from shrike.adapters.llm.openai import OpenAIProvider
from shrike.adapters.persistence.analysis import SqlSpendingLedger, initialize_budget
from shrike.adapters.persistence.database import Database
from shrike.adapters.persistence.execution import SqlProviderAdmission
from shrike.adapters.persistence.models import AiSpendEntry, ReviewExecution, ReviewJob
from shrike.adapters.persistence.publication import SqlPublicationStore
from shrike.analysis_config import AnalysisSettings
from shrike.application.publication import publish_review
from shrike.domain.access import ReadScope, RepositoryGrant
from shrike.domain.ai_budget import PriceProfile
from shrike.domain.review import ReviewError
from shrike.domain.states import JobState
from shrike_worker.config import QueueSettings
from shrike_worker.runtime import Runtime

pytestmark = pytest.mark.integration
MODEL = "gpt-6-luna"
SCOPE = ReadScope((RepositoryGrant(710001, 810001),))


def hosted() -> AnalysisSettings:
    return AnalysisSettings(
        provider="openai",
        model=MODEL,
        live_enabled=True,
        allow_private=True,
        allowlist=MODEL,
        queued_hosted_enabled=True,
    )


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


def reply(findings: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "model": MODEL,
        "status": "completed",
        "output": [
            {
                "type": "message",
                "content": [{"type": "output_text", "text": json.dumps({"findings": findings})}],
            }
        ],
        "usage": {"input_tokens": 900, "output_tokens": 60},
    }


FINDING = {
    "category": "correctness",
    "severity": "high",
    "confidence": 0.9,
    "path": "demo.py",
    "line": 1,
    "problem": "Dividing by the literal zero always raises ZeroDivisionError",
    "suggestion": "Use a nonzero denominator or validate the divisor first",
    "evidence": "10 / 0",
    "rule": "division-by-zero",
}


def runtime(
    database: Database,
    github: PublishingGitHub,
    queue_settings: QueueSettings,
    handle: Callable[[httpx.Request], httpx.Response],
    **kwargs: Any,
) -> tuple[Runtime, OpenAIProvider]:
    provider = OpenAIProvider(
        MODEL, SecretStr("synthetic-key"), transport=httpx.MockTransport(handle)
    )
    return (
        Runtime(
            database,
            github,
            12345,
            queue_settings.model_copy(update={"concurrency": 1}),
            hosted(),
            analyzer=NoopAnalyzer(),
            provider=provider,
            pricing=profile(),
            ledger=SqlSpendingLedger(database),
            **kwargs,
        ),
        provider,
    )


def test_hosted_review_reserves_settles_and_never_resends(
    database: Database, queue_settings: QueueSettings
) -> None:
    initialize_budget(database, 0, confirmed=True)
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json=reply([FINDING]))

    github = PublishingGitHub()
    _, envelope = prepare(database, github)
    worker, provider = runtime(database, github, queue_settings, handle)
    try:
        worker.consume(envelope)
        worker.consume(envelope)  # Broker redelivery of a completed job.
    finally:
        worker.close()
    assert len(calls) == 1
    body = json.loads(calls[0].content)
    assert body["model"] == MODEL and body["store"] is False
    with database.session() as session:
        job = session.get(ReviewJob, envelope.record_id)
        assert job is not None and job.state == JobState.COMPLETED and job.attempt_count == 1
        assert job.result is not None and job.result["provider"] == "openai"
        assert [f["analyzers"] for f in job.result["findings"]] == [["openai"]]
        execution = session.scalar(select(ReviewExecution))
        assert execution is not None and execution.provider == "openai"
        entry = session.scalar(select(AiSpendEntry))
        assert entry is not None and entry.state == "settled"
        assert entry.input_tokens == 900 and entry.settled_micro == 120
    assert provider.client.is_closed


def test_hosted_timeout_holds_reservation_until_operator_reconciles(
    database: Database, queue_settings: QueueSettings
) -> None:
    initialize_budget(database, 0, confirmed=True)

    def handle(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("PRIVATE_SOURCE_SENTINEL")

    github = PublishingGitHub()
    _, envelope = prepare(database, github)
    worker, _ = runtime(database, github, queue_settings, handle)
    try:
        worker.consume(envelope)
    finally:
        worker.close()
    ledger = SqlSpendingLedger(database)
    with database.session() as session:
        job = session.get(ReviewJob, envelope.record_id)
        assert job is not None and job.state == JobState.COMPLETED
        assert job.result is not None and job.result["status"] == "static_only"
        assert job.result["reason"] == "provider_timeout"
        assert "PRIVATE_SOURCE_SENTINEL" not in json.dumps(job.result)
    summary = ledger.summary()
    unsettled = summary["unsettled"]
    assert isinstance(unsettled, list) and len(unsettled) == 1
    assert unsettled[0]["state"] == "uncertain" and summary["reserved_unsettled_usd"] != "0.000000"
    with pytest.raises(ReviewError, match="invalid_usage"):
        ledger.reconcile(unsettled[0]["call_id"], -1, 0)
    assert ledger.reconcile(unsettled[0]["call_id"], 900, 0) == 90
    assert ledger.summary()["unsettled"] == []


def test_hosted_hard_stop_prevents_any_request(
    database: Database, queue_settings: QueueSettings
) -> None:
    initialize_budget(database, 8999990, confirmed=True)

    def handle(request: httpx.Request) -> httpx.Response:
        pytest.fail("Budget denial must not reach the provider transport")

    github = PublishingGitHub()
    _, envelope = prepare(database, github)
    worker, _ = runtime(database, github, queue_settings, handle)
    try:
        worker.consume(envelope)
    finally:
        worker.close()
    with database.session() as session:
        job = session.get(ReviewJob, envelope.record_id)
        assert job is not None and job.state == JobState.COMPLETED
        assert job.result is not None and job.result["reason"] == "budget_exceeded"
        assert session.scalar(select(func.count()).select_from(AiSpendEntry)) == 0


def test_rate_limited_rejection_settles_at_zero_and_is_not_retried(
    database: Database, queue_settings: QueueSettings
) -> None:
    initialize_budget(database, 0, confirmed=True)
    calls: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(429, text="PRIVATE_SOURCE_SENTINEL")

    github = PublishingGitHub()
    _, envelope = prepare(database, github)
    worker, _ = runtime(database, github, queue_settings, handle)
    try:
        worker.consume(envelope)
        worker.consume(envelope)
    finally:
        worker.close()
    assert len(calls) == 1
    summary = SqlSpendingLedger(database).summary()
    assert summary["unsettled"] == [] and summary["settled_usd"] == "0.000000"


def test_completed_review_is_auto_published_once(
    database: Database, queue_settings: QueueSettings
) -> None:
    github = PublishingGitHub()
    _, envelope = prepare(database, github)
    published: list[UUID] = []

    def publish(job_id: UUID) -> object:
        published.append(job_id)
        return publish_review(job_id, SCOPE, SqlPublicationStore(database), github, 12345)

    worker = Runtime(
        database, github, 12345, queue_settings, analyzer=NoopAnalyzer(), publish=publish
    )
    worker.consume(envelope)
    worker.consume(envelope)
    assert published == [envelope.record_id]
    assert github.calls.count("create_review") == 1
    assert len(github.plans) == 1 and len(github.plans[0].comments) == 1


def test_publication_failure_never_changes_completed_review(
    database: Database, queue_settings: QueueSettings
) -> None:
    github = PublishingGitHub()
    _, envelope = prepare(database, github)

    def publish(job_id: UUID) -> object:
        raise RuntimeError("PRIVATE_SOURCE_SENTINEL")

    Runtime(
        database, github, 12345, queue_settings, analyzer=NoopAnalyzer(), publish=publish
    ).consume(envelope)
    with database.session() as session:
        job = session.get(ReviewJob, envelope.record_id)
        assert job is not None and job.state == JobState.COMPLETED


def test_unfinished_review_is_not_published(
    database: Database, queue_settings: QueueSettings
) -> None:
    github = PublishingGitHub()
    _, envelope = prepare(database, github)
    SqlProviderAdmission(database, "mock:mock-v1", 1).acquire()
    published: list[UUID] = []
    Runtime(
        database, github, 12345, queue_settings, analyzer=NoopAnalyzer(), publish=published.append
    ).consume(envelope)
    with database.session() as session:
        job = session.get(ReviewJob, envelope.record_id)
        assert job is not None and job.state == JobState.PENDING
    assert published == []
