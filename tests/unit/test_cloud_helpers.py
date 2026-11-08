import hashlib
import importlib.util
import json
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest.mock import Mock

import pytest

from shrike.cloud_database import ROLES, bootstrap


def load(name: str, path: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_cleanup_only_deletes_expired_objects_in_own_bucket() -> None:
    module = load("cleanup", "infra/scanner/cleanup.py")
    s3 = Mock()
    expired, live = "scans/" + "a" * 36 + "/input.json", "scans/" + "b" * 36 + "/output.json"
    s3.list_objects_v2.return_value = {
        "Contents": [{"Key": expired}, {"Key": live}, {"Key": "releases/other.py"}]
    }
    s3.head_object.side_effect = [
        {"Metadata": {"expires-at": "1"}},
        {"Metadata": {"expires-at": str(time.time() + 60)}},
    ]
    assert module.clean(s3, "synthetic-scans", time.time()) == 1
    s3.delete_object.assert_called_once_with(Bucket="synthetic-scans", Key=expired)
    s3.list_objects_v2.assert_called_once_with(
        Bucket="synthetic-scans", Prefix="scans/", MaxKeys=1000
    )


def test_cleanup_overflow_is_visible_and_cannot_delete_release_assets() -> None:
    module = load("cleanup", "infra/scanner/cleanup.py")
    s3 = Mock()
    s3.list_objects_v2.return_value = {"Contents": [], "IsTruncated": True}
    with pytest.raises(RuntimeError, match="backlog"):
        module.clean(s3, "synthetic-scans", time.time())
    assert not s3.delete_object.called


def test_host_rejects_shell_input_and_unpinned_images_before_any_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load("agent", "infra/scanner/agent.py")
    execute = Mock(side_effect=AssertionError("No subprocess allowed"))
    monkeypatch.setattr(module.subprocess, "run", execute)
    with pytest.raises(ValueError, match="Invalid job"):
        module.run("; echo unsafe", {})
    with pytest.raises(ValueError, match="Unpinned"):
        module.run(
            "11111111-1111-1111-1111-111111111111",
            {"bucket": "synthetic", "region": "us-east-1", "image": "attacker:latest"},
        )
    assert not execute.called


def test_container_janitor_only_stops_expired_exact_owned_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load("agent", "infra/scanner/agent.py")
    identifier = "a" * 64
    calls = []

    def execute(args: list[str], **kwargs: Any) -> Any:
        calls.append(args)
        if args[1] == "ps":
            return Mock(stdout=(identifier + "\n").encode())
        if args[1] == "inspect":
            return Mock(
                stdout=json.dumps(
                    [
                        {
                            "Config": {
                                "Labels": {
                                    "shrike.scan": "true",
                                    "shrike.fleet": "shrike-test",
                                    "shrike.expires": "1",
                                }
                            }
                        }
                    ]
                ).encode()
            )
        return Mock()

    monkeypatch.setattr(module.subprocess, "run", execute)
    module.cleanup_containers("shrike-test")
    assert calls[-1] == ["docker", "rm", "--force", identifier]
    assert "label=shrike.fleet=shrike-test" in calls[0]
    with pytest.raises(ValueError):
        module.cleanup_containers("*; arbitrary")


class MissingVersion(Exception):
    response = {"Error": {"Code": "ResourceNotFoundException"}}


class FakeSecrets:
    def __init__(self) -> None:
        self.values = {
            "master": json.dumps(
                {"username": "synthetic-admin", "password": "SYNTHETIC_PRIVATE_PASSWORD"}
            )
        }
        self.puts = 0

    def get_secret_value(self, SecretId: str) -> dict[str, str]:
        if SecretId not in self.values:
            raise MissingVersion
        return {"SecretString": self.values[SecretId]}

    def put_secret_value(self, SecretId: str, SecretString: str) -> None:
        self.puts += 1
        self.values[SecretId] = SecretString


def test_database_bootstrap_reuses_persisted_passwords_and_requires_tls() -> None:
    sm = FakeSecrets()
    # MagicMock provides both transaction/cursor context managers.
    from unittest.mock import MagicMock

    connect = MagicMock()
    cursor = connect.return_value.__enter__.return_value.cursor.return_value.__enter__.return_value
    cursor.fetchone.return_value = None
    config = {
        "SHRIKE_DATABASE_HOST": "synthetic.us-east-1.rds.amazonaws.com",
        "AWS_REGION": "us-east-1",
        "RDS_MASTER_SECRET_ARN": "master",
    }
    config.update({"DATABASE_" + service.upper() + "_SECRET_ARN": service for service in ROLES})
    bootstrap(sm, connect, config)
    saved = dict(sm.values)
    bootstrap(sm, connect, config)
    assert sm.puts == 4 and sm.values == saved
    assert connect.call_args.kwargs["sslmode"] == "verify-full"
    assert connect.call_args.kwargs["sslrootcert"] == "/etc/ssl/certs/shrike-rds.crt"
    with pytest.raises(ValueError, match="host"):
        bootstrap(sm, connect, config | {"SHRIKE_DATABASE_HOST": "attacker.example"})
    sm.values["api"] = sm.values["api"].replace("verify-full", "disable")
    with pytest.raises(ValueError, match="credential mismatch"):
        bootstrap(sm, connect, config)


@pytest.mark.parametrize(
    "condition", ["success", "expired", "future", "malformed", "duplicate", "timeout"]
)
def test_host_bounds_input_results_and_cleans_without_running_repository_code(
    condition: str,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    module = load("agent", "infra/scanner/agent.py")
    source = "value = missing\n"
    job = "11111111-1111-1111-1111-111111111111"
    body = {
        "version": 1,
        "job_id": job,
        "expires_at": time.time() + 25,
        "sha256": hashlib.sha256(source.encode()).hexdigest(),
        "content": source,
    }
    if condition == "expired":
        body["expires_at"] = 1
    if condition == "future":
        body["expires_at"] = time.time() + 3600
    if condition == "malformed":
        body["unexpected"] = "untrusted"

    def flock(*args: Any) -> None:
        if condition == "duplicate":
            raise BlockingIOError

    monkeypatch.setitem(sys.modules, "fcntl", SimpleNamespace(flock=flock, LOCK_EX=1, LOCK_NB=2))
    monkeypatch.setitem(sys.modules, "resource", SimpleNamespace(setrlimit=Mock(), RLIMIT_FSIZE=1))
    monkeypatch.setattr(module, "Path", lambda _: tmp_path)
    transfers = []

    def transfer(*args: str, **kwargs: Any) -> bytes:
        transfers.append((args, kwargs))
        return json.dumps(body).encode() if args[:2] == ("s3", "cp") else b""

    runs = []

    def execute(args: list[str], **kwargs: Any) -> Any:
        runs.append(args)
        if args[1] == "run":
            assert kwargs["input"] == source.encode()
            assert "--network=none" in args and "--read-only" in args and "--pull=never" in args
            assert not any("mount" in arg or arg == "--env" for arg in args)
            if condition == "timeout":
                raise module.subprocess.TimeoutExpired(args, 1)
            kwargs["stdout"].write(b'[{"code":"F821","location":{"row":1}}]')
        return SimpleNamespace(returncode=1)

    monkeypatch.setattr(module, "aws", transfer)
    monkeypatch.setattr(module.subprocess, "run", execute)
    config = {
        "bucket": "synthetic-scans",
        "region": "us-east-1",
        "fleet": "shrike-test",
        "image": "000000000000.dkr.ecr.us-east-1.amazonaws.com/shrike-test-ruff@sha256:" + "a" * 64,
    }
    if condition == "success":
        module.run(job, config)
        published = json.loads(transfers[-2][1]["stdin"])
        assert published["findings"] == [{"rule": "F821", "line": 1}]
        assert source not in json.dumps(published)
    else:
        with pytest.raises((ValueError, module.subprocess.TimeoutExpired)):
            module.run(job, config)
    if condition == "duplicate":
        assert not transfers and not runs
    else:
        assert runs[-1] == ["docker", "rm", "--force", "shrike-scan-" + job]
        assert transfers[-1][0][:2] == ("s3", "rm")


def test_publish_and_deploy_wrappers_refuse_without_approval_before_clients(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    for script in ("scripts/cloud_release.py", "scripts/run_deployment.py"):
        module = load("entry", script)
        create = Mock(side_effect=AssertionError("No AWS client before approval"))
        monkeypatch.setattr(module, "client", create)
        monkeypatch.delenv("SHRIKE_PUBLISH_APPROVED", raising=False)
        monkeypatch.delenv("SHRIKE_DEPLOY_APPROVED", raising=False)
        monkeypatch.setattr(
            sys,
            "argv",
            [
                script,
                "--account",
                "000000000000",
                "--environment",
                "demo",
                "--commit",
                "a" * 40,
                "--output",
                str(tmp_path / "release.json"),
            ],
        )
        assert module.main() == 2
        assert not create.called
