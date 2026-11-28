"""Guarded construction of the hosted provider for the automatic queue (ADR 0009).

Every gate fails closed. Nothing here sends a request; the review engine still reserves a
conservative estimate in the shared PostgreSQL ledger before each single paid attempt.
"""

import os

from pydantic import SecretStr

from shrike.adapters.llm.openai import OpenAIProvider
from shrike.analysis_config import AnalysisSettings
from shrike.domain.ai_budget import PriceProfile
from shrike.domain.review import ReviewError


def automated_environment() -> bool:
    """CI and test processes must never construct a real hosted client."""
    return bool(
        os.environ.get("CI")
        or os.environ.get("PYTEST_CURRENT_TEST")
        or os.environ.get("APP_ENV") == "test"
    )


def require_queued_hosted(config: AnalysisSettings, concurrency: int) -> None:
    if config.provider == "mock":
        return
    if not config.queued_hosted_enabled:
        raise ReviewError("queued_provider_must_be_mock")
    if concurrency != 1:
        # One paid request in flight per worker process; the ledger also caps global slots.
        raise ReviewError("queued_hosted_requires_single_concurrency")
    if not config.live_enabled or config.model not in config.model_allowlist():
        raise ReviewError("live_not_enabled")


def load_pricing(config: AnalysisSettings) -> PriceProfile:
    if config.pricing_path is None:
        raise ReviewError("pricing_unavailable")
    try:
        with config.pricing_path.open("rb") as handle:
            raw = handle.read(16385)
    except OSError:
        raise ReviewError("pricing_unavailable") from None
    if len(raw) > 16384:
        raise ReviewError("pricing_unavailable")
    try:
        profile = PriceProfile.model_validate_json(raw)
    except ValueError:
        raise ReviewError("pricing_unavailable") from None
    profile.check(config.model, live=True)
    return profile


def open_provider(config: AnalysisSettings) -> OpenAIProvider:
    if automated_environment():
        raise ReviewError("live_not_enabled")
    return OpenAIProvider(
        config.model, SecretStr(os.environ.get("LLM_API_KEY", "")), timeout=config.timeout
    )
