import hashlib
import io
import json
import os
import ssl
from types import SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest
from pydantic import SecretStr, ValidationError

from shrike.adapters.analysis.ssm import SsmRuffAnalyzer
from shrike.cloud_config import CloudSettings
from shrike.domain.review import ReviewError, SelectedFile
from shrike_worker.celery_app import create_app
from shrike_worker.config import QueueSettings
from shrike_worker.redis_iam import ElastiCacheCredentials


def cloud() -> CloudSettings:
    return CloudSettings(
        scanner="ssm",
        bucket="shrike-synthetic-scans",
        document="arn:aws:ssm:us-east-1:000000000000:document/shrike-demo-scan",
        document_version="1",
        fleet="shrike-demo",
    )


class FakeS3:
    def __init__(self) -> None:
        self.input: dict[str, Any] = {}
        self.deleted: list[str] = []
        self.change: dict[str, Any] = {}

    def put_object(self, **kwargs: Any) -> None:
        assert kwargs["ServerSideEncryption"] == "AES256"
        assert float(kwargs["Metadata"]["expires-at"]) > 0
        self.input = json.loads(kwargs["Body"])

    def get_object(self, **kwargs: Any) -> dict[str, Any]:
        return {
            "Body": io.BytesIO(
                json.dumps(
                    {
                        "version": 1,
                        "job_id": self.input["job_id"],
                        "sha256": self.input["sha256"],
                        "analyzer": SsmRuffAnalyzer.version,
                        "findings": [{"rule": "F821", "line": 2}],
                        **self.change,
                    }
                ).encode()
            )
        }

    def delete_object(self, **kwargs: Any) -> None:
        self.deleted.append(kwargs["Key"])


class FakeSSM:
    def __init__(self) -> None:
        self.request: dict[str, Any] = {}
        self.status = "Success"
        self.cancel = Mock()

    def describe_instance_information(self, **kwargs: Any) -> dict[str, Any]:
        return {"InstanceInformationList": [{"InstanceId": "i-synthetic", "PingStatus": "Online"}]}

    def send_command(self, **kwargs: Any) -> dict[str, Any]:
        self.request = kwargs
        return {"Command": {"CommandId": "synthetic-command"}}

    def get_command_invocation(self, **kwargs: Any) -> dict[str, str]:
        return {"Status": self.status, "StandardOutputContent": "PRIVATE_SOURCE_SENTINEL"}

    def cancel_command(self, **kwargs: Any) -> None:
        self.cancel(**kwargs)


def test_remote_scanner_uses_only_id_command_and_validates_changed_evidence() -> None:
    s3, ssm = FakeS3(), FakeSSM()
    analyzer = SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm).with_timeout(7)
    source = SelectedFile(
        path="private.py", content="value = 1\nvalue = missing\n", changed_lines=(2,)
    )
    findings = analyzer.analyze(source)
    assert findings[0].path == "private.py" and findings[0].line == 2
    assert findings[0].evidence == "value = missing"
    assert ssm.request["DocumentVersion"] == "1"
    assert list(ssm.request["Parameters"]) == ["JobId"]
    assert "missing" not in json.dumps(ssm.request) and "private.py" not in json.dumps(ssm.request)
    assert len(s3.deleted) == 2 and analyzer.timeout == 7
    assert s3.input["sha256"] == hashlib.sha256(source.content.encode()).hexdigest()
    assert not analyzer.analyze(source.model_copy(update={"changed_lines": (1,)}))


@pytest.mark.parametrize(
    "change",
    [
        {"job_id": "wrong"},
        {"version": True},
        {"sha256": "0" * 64},
        {"analyzer": "different"},
        {"unexpected": "PRIVATE_SOURCE_SENTINEL"},
        {"findings": [{"rule": "F821", "line": 500}]},
        {"findings": [{"rule": "arbitrary", "line": 1}]},
        {"findings": [{"rule": "F821", "line": True}]},
    ],
)
def test_remote_scanner_rejects_untrusted_results_and_cleans(change: dict[str, Any]) -> None:
    s3, ssm = FakeS3(), FakeSSM()
    s3.change = change
    with pytest.raises(ReviewError):
        SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm).analyze(
            SelectedFile(path="a.py", content="missing\n", changed_lines=(1,))
        )
    assert len(s3.deleted) == 2 and ssm.cancel.call_count == 1


def test_remote_scanner_failure_timeout_and_permission_errors_are_safe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source = SelectedFile(path="a.py", content="missing\n", changed_lines=(1,))
    s3, ssm = FakeS3(), FakeSSM()
    ssm.status = "Failed"
    with pytest.raises(ReviewError, match="scanner_failed"):
        SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm).analyze(source)
    ssm.send_command = Mock(side_effect=RuntimeError("PRIVATE_KEY_SENTINEL"))  # type: ignore[method-assign]
    with pytest.raises(ReviewError, match="scanner_failed") as error:
        SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm).analyze(source)
    assert "SENTINEL" not in str(error.value)
    ssm = FakeSSM()
    clock = iter([0.0, 99.0])
    monkeypatch.setattr("shrike.adapters.analysis.ssm.time.monotonic", lambda: next(clock))
    with pytest.raises(ReviewError, match="scanner_failed"):
        SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm, timeout=1).analyze(source)
    assert ssm.cancel.call_count == 1


def test_cloud_is_explicit_and_does_not_read_sdk_in_local_mode() -> None:
    assert CloudSettings().scanner == "docker"
    with pytest.raises(ValidationError):
        CloudSettings(scanner="ssm")
    with pytest.raises(ValidationError):
        CloudSettings(**(cloud().model_dump() | {"document_version": "$LATEST"}))


def test_scanner_absence_is_retryable_and_iam_denial_is_sanitized() -> None:
    from datetime import UTC, datetime

    source = SelectedFile(path="a.py", content="missing\n", changed_lines=(1,))
    s3, ssm = FakeS3(), FakeSSM()
    ssm.describe_instance_information = Mock(  # type: ignore[method-assign]
        return_value={"InstanceInformationList": []}
    )
    with pytest.raises(ReviewError, match="scanner_unavailable") as error:
        SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm).analyze(source)
    assert error.value.retry_at is not None and error.value.retry_at > datetime.now(UTC)
    assert not s3.input

    class Denied(Exception):
        response = {"Error": {"Code": "AccessDeniedException"}}

    ssm.describe_instance_information = Mock(  # type: ignore[method-assign]
        side_effect=Denied("PRIVATE_SOURCE_SENTINEL")
    )
    with pytest.raises(ReviewError, match="scanner_access_denied") as error:
        SsmRuffAnalyzer(cloud(), s3=s3, ssm=ssm).analyze(source)
    assert "SENTINEL" not in str(error.value)


def iam_settings() -> QueueSettings:
    return QueueSettings(
        broker_url=SecretStr("rediss://synthetic.cache.amazonaws.com:6379/0"),
        broker_auth="iam",
        cache_user="shrike-demo-celery",
        cache_group="shrike-demo",
    )


def test_redis_tls_is_required_and_iam_provider_reaches_both_connection_factories() -> None:
    app = create_app(iam_settings())
    try:
        assert app.conf.broker_use_ssl == {
            "ssl_cert_reqs": ssl.CERT_REQUIRED,
            "ssl_check_hostname": True,
        }
        for connection in (app.connection_for_read(), app.connection_for_write()):
            assert isinstance(connection.credential_provider, ElastiCacheCredentials)
            assert connection.credential_provider.user == "shrike-demo-celery"
            assert connection.password is None
    finally:
        app.close()
    values = iam_settings().model_dump()
    for url in (
        "redis://synthetic.cache.amazonaws.com:6379/0",
        "rediss://user:password@synthetic.cache.amazonaws.com/0",
        "rediss://untrusted.example/0",
    ):
        with pytest.raises(ValidationError):
            QueueSettings(**(values | {"broker_url": SecretStr(url)}))


def test_redis_iam_refreshes_frozen_role_credentials_without_static_cache() -> None:
    session = Mock()
    creds = SimpleNamespace(
        access_key="SYNTHETIC_ACCESS", secret_key="synthetic-secret", token="synthetic-session"
    )
    session.get_credentials.return_value.get_frozen_credentials.return_value = creds
    provider = ElastiCacheCredentials(
        "us-east-1", "shrike-demo", "shrike-demo-celery", session=session
    )
    for _ in range(2):
        user, token = provider.get_credentials()
        assert user == "shrike-demo-celery" and "X-Amz-Expires=900" in token
        assert "Action=connect" in token and "User=shrike-demo-celery" in token
        assert "synthetic-secret" not in token
    assert session.get_credentials.call_count == 2


def test_telemetry_drops_untrusted_attributes_and_is_disabled_by_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from shrike import observability as module

    monkeypatch.delenv("SHRIKE_OTEL_ENABLED", raising=False)
    monkeypatch.setattr(module, "_pid", None)
    module.configure("api")
    assert module._pid is None
    tracer, meter = Mock(), Mock()
    from contextlib import nullcontext

    tracer.start_as_current_span.return_value = nullcontext()
    monkeypatch.setattr(module, "_tracer", tracer)
    monkeypatch.setattr(module, "_meter", meter)
    monkeypatch.setattr(module, "_pid", os.getpid())
    monkeypatch.setattr(module, "_service", "api")
    module.record("PRIVATE_SOURCE_SENTINEL", "ok")
    assert not tracer.start_as_current_span.called
    module.record("http", "ok", 0.1)
    assert tracer.start_as_current_span.call_args.kwargs["attributes"] == {
        "service": "api",
        "stage": "http",
        "outcome": "ok",
        "deployment": "local",
    }
    assert tracer.start_as_current_span.call_args.kwargs["record_exception"] is False
    module.gauge("PRIVATE_TOKEN", 1)
    assert not meter.create_gauge.called
    module.gauge("queue_pending", 5)
    assert meter.create_gauge.call_args.args == ("shrike.queue_pending",)
