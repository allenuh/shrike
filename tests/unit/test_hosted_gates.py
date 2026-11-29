"""ADR 0009 gates: the queued hosted provider and auto-publication fail closed."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import SecretStr, ValidationError

from shrike.adapters.persistence.database import Database
from shrike.analysis_config import AnalysisSettings
from shrike.config import Settings
from shrike.domain.ai_budget import LIVE_EVAL_REQUEST_CEILING
from shrike.domain.review import ReviewError
from shrike.hosted import load_pricing, open_provider, require_queued_hosted
from shrike_worker.config import QueueSettings
from shrike_worker.runtime import Runtime

MODEL = "gpt-6-luna"


def hosted(**overrides: Any) -> AnalysisSettings:
    values: dict[str, Any] = {
        "provider": "openai",
        "model": MODEL,
        "live_enabled": True,
        "allowlist": MODEL,
        "queued_hosted_enabled": True,
        **overrides,
    }
    return AnalysisSettings(**values)


def queue(concurrency: int = 1) -> QueueSettings:
    return QueueSettings(
        broker_url=SecretStr("redis://:" + "x" * 32 + "@127.0.0.1:6379/0"),
        concurrency=concurrency,
    )


def test_mock_default_needs_no_gate() -> None:
    require_queued_hosted(AnalysisSettings(provider="mock"), 2)


@pytest.mark.parametrize(
    ("config", "concurrency", "code"),
    [
        (hosted(queued_hosted_enabled=False), 1, "queued_provider_must_be_mock"),
        (hosted(), 2, "queued_hosted_requires_single_concurrency"),
        (hosted(live_enabled=False), 1, "live_not_enabled"),
        (hosted(allowlist="other-model"), 1, "live_not_enabled"),
        (hosted(allowlist=""), 1, "live_not_enabled"),
    ],
)
def test_queue_gates_refuse(config: AnalysisSettings, concurrency: int, code: str) -> None:
    with pytest.raises(ReviewError, match=code):
        require_queued_hosted(config, concurrency)


def test_runtime_refuses_before_touching_database_or_network() -> None:
    database = cast(Database, object())
    with pytest.raises(ReviewError, match="queued_provider_must_be_mock"):
        Runtime(database, cast(Any, None), 1, queue(), hosted(queued_hosted_enabled=False))
    with pytest.raises(ReviewError, match="pricing_unavailable"):
        Runtime(database, cast(Any, None), 1, queue(), hosted())


def write_profile(tmp_path: Path, **overrides: Any) -> Path:
    now = datetime.now(UTC)
    data = {
        "model": MODEL,
        "source": "https://developers.openai.com/api/docs/pricing",
        "verified_at": (now - timedelta(minutes=1)).isoformat(),
        "expires_at": (now + timedelta(hours=1)).isoformat(),
        "input_usd_per_million": "0.10",
        "output_usd_per_million": "0.50",
        "byte_token_bound_approved": True,
        **overrides,
    }
    path = tmp_path / "price.json"
    path.write_text(json.dumps(data))
    return path


def test_pricing_must_be_fresh_matching_and_token_bound_approved(tmp_path: Path) -> None:
    assert load_pricing(hosted(pricing_path=write_profile(tmp_path))).model == MODEL
    for overrides, code in (
        ({"model": "other-model"}, "pricing_unavailable"),
        ({"byte_token_bound_approved": False}, "token_bound_unverified"),
        ({"source": "https://example.com/prices"}, "pricing_unavailable"),
    ):
        with pytest.raises(ReviewError, match=code):
            load_pricing(hosted(pricing_path=write_profile(tmp_path, **overrides)))
    with pytest.raises(ReviewError, match="pricing_unavailable"):
        load_pricing(hosted(pricing_path=tmp_path / "missing.json"))


def test_tests_can_never_construct_a_real_client(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "synthetic-key-not-real")
    with pytest.raises(ReviewError, match="live_not_enabled"):
        open_provider(hosted())


def test_auto_publish_requires_live_publishing_and_grants(tmp_path: Path) -> None:
    key = tmp_path / "synthetic.pem"
    key.write_text("not a real key")
    base: dict[str, Any] = {
        "database_url": SecretStr("postgresql+psycopg://user@localhost/shrike"),
        "github_auto_publish_enabled": True,
        "github_app_id": 1,
        "github_app_private_key_path": key,
    }
    for extra in (
        {},
        {"github_mode": "live", "github_publish_repository_grants": "1:2"},
        {"github_publishing_enabled": True, "github_publish_repository_grants": "1:2"},
        {"github_mode": "live", "github_publishing_enabled": True},
    ):
        with pytest.raises(ValidationError, match="Automatic publication"):
            Settings(**base, **extra)
    settings = Settings(
        **base,
        github_mode="live",
        github_publishing_enabled=True,
        github_publish_repository_grants="1:2",
    )
    assert settings.github_auto_publish_enabled


def test_live_eval_ceiling_setting_matches_the_ledger(monkeypatch: pytest.MonkeyPatch) -> None:
    assert LIVE_EVAL_REQUEST_CEILING == 32
    monkeypatch.setenv("LLM_LIVE_EVAL_MAX_REQUESTS", "32")
    assert AnalysisSettings().live_eval_max == 32
    monkeypatch.setenv("LLM_LIVE_EVAL_MAX_REQUESTS", "33")
    with pytest.raises(ValidationError):
        AnalysisSettings()
    monkeypatch.delenv("LLM_LIVE_EVAL_MAX_REQUESTS")
    assert AnalysisSettings().live_eval_max == 0
