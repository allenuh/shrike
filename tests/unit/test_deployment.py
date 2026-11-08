import copy
import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest

from shrike.deployment import DeploymentConfig, Manifest, deploy, render, restore


def config() -> DeploymentConfig:
    prefix = "shrike-demo"
    return DeploymentConfig(
        environment="demo",
        region="us-east-1",
        account_id="000000000000",
        cluster=prefix,
        subnet="subnet-11111111",
        migration_security_group="sg-11111111",
        repositories={
            k: f"000000000000.dkr.ecr.us-east-1.amazonaws.com/{prefix}-{k}"
            for k in ("backend", "web", "tls", "ruff")
        },
        assets_bucket="shrike-demo-assets-000000000000",
        scanner_document="synthetic-document",
        scanner_document_version="1",
        scanner_fleet=prefix,
        alerts_topic="synthetic-alerts",
    )


def manifest() -> Manifest:
    return Manifest(
        commit="a" * 40,
        images={k: v + "@sha256:" + "b" * 64 for k, v in config().repositories.items()},
        scanner_asset_key="releases/" + "a" * 40 + "/agent.py",
        scanner_asset_sha256="c" * 64,
        cleanup_asset_key="releases/" + "a" * 40 + "/cleanup.zip",
        cleanup_asset_sha256="A" * 43 + "=",
    )


def definition(service: str) -> dict[str, Any]:
    prefix = f"arn:aws:iam::000000000000:role/shrike-demo-{service}"
    return {
        "family": "shrike-demo-" + service,
        "executionRoleArn": prefix + "-execution",
        "taskRoleArn": prefix + "-task",
        "networkMode": "awsvpc",
        "cpu": "256",
        "memory": "512",
        "containerDefinitions": [
            {
                "name": "app",
                "image": "old",
                "user": "10001:10001",
                "readonlyRootFilesystem": True,
                "environment": [
                    {"name": "AI_PROVIDER", "value": "mock"},
                    {"name": "GITHUB_PUBLISHING_ENABLED", "value": "false"},
                ],
            }
        ],
        "taskDefinitionArn": "metadata-not-registrable",
        "revision": 1,
    }


def arn(service: str, revision: int = 1) -> str:
    return f"arn:aws:ecs:us-east-1:000000000000:task-definition/shrike-demo-{service}:{revision}"


class FakeECS:
    def __init__(self) -> None:
        self.current = {s: arn(s) for s in ("api", "web", "worker", "dispatcher")}
        self.updated: list[dict[str, Any]] = []
        self.registered: list[dict[str, Any]] = []
        self.migration_exit = 0
        self.circuit_rollback = False
        self.waiter = Mock()
        self.stop_task = Mock()

    def describe_services(self, **kwargs: Any) -> dict[str, Any]:
        return {
            "services": [
                {
                    "serviceName": service,
                    "taskDefinition": task,
                    "desiredCount": 1,
                    "runningCount": 1,
                    "deployments": [{"status": "PRIMARY", "rolloutState": "COMPLETED"}],
                }
                for service, task in self.current.items()
            ]
        }

    def describe_task_definition(self, **kwargs: Any) -> dict[str, Any]:
        return {"taskDefinition": definition(kwargs["taskDefinition"].removeprefix("shrike-demo-"))}

    def register_task_definition(self, **kwargs: Any) -> dict[str, Any]:
        self.registered.append(kwargs)
        return {
            "taskDefinition": {
                "taskDefinitionArn": arn(kwargs["family"].removeprefix("shrike-demo-"), 2)
            }
        }

    def run_task(self, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["networkConfiguration"]["awsvpcConfiguration"]["assignPublicIp"] == "DISABLED"
        return {"tasks": [{"taskArn": "synthetic-migration"}]}

    def get_waiter(self, name: str) -> Any:
        return self.waiter

    def describe_tasks(self, **kwargs: Any) -> dict[str, Any]:
        return {"tasks": [{"containers": [{"exitCode": self.migration_exit}]}]}

    def update_service(self, **kwargs: Any) -> None:
        self.updated.append(kwargs)
        if not self.circuit_rollback:
            self.current[kwargs["service"]] = kwargs["taskDefinition"]


def test_release_uses_digests_migration_before_updates_and_snapshot(tmp_path: Path) -> None:
    ecs = FakeECS()
    output = tmp_path / "release.json"
    deploy(ecs, config(), manifest(), output)
    snapshot = json.loads(output.read_text())
    assert snapshot["status"] == "deployed" and snapshot["previous"]["api"][
        "task_definition"
    ] == arn("api")
    assert len(ecs.registered) == 5 and len(ecs.updated) == 4
    assert ecs.registered[0]["family"] == "shrike-demo-migration"
    assert "revision" not in ecs.registered[0] and "taskDefinitionArn" not in ecs.registered[0]
    assert all("@sha256:" in r["containerDefinitions"][0]["image"] for r in ecs.registered)
    with pytest.raises(FileExistsError):
        deploy(ecs, config(), manifest(), output)


def test_failed_or_timed_out_migration_never_updates_services(tmp_path: Path) -> None:
    for timeout in (False, True):
        ecs = FakeECS()
        ecs.migration_exit = 1
        if timeout:
            ecs.waiter.wait.side_effect = RuntimeError("PRIVATE_SECRET_SENTINEL")
        path = tmp_path / f"migration-{timeout}.json"
        with pytest.raises(ValueError):
            deploy(ecs, config(), manifest(), path)
        assert not ecs.updated
        assert json.loads(path.read_text())["status"] == "failed_before_service_update"
        assert ecs.stop_task.call_count == int(timeout)
        assert "SENTINEL" not in path.read_text()


def test_stable_old_revision_is_not_misreported_as_success_and_restores(tmp_path: Path) -> None:
    ecs = FakeECS()
    ecs.circuit_rollback = True
    path = tmp_path / "rollback.json"
    with pytest.raises(ValueError, match="unhealthy"):
        deploy(ecs, config(), manifest(), path)
    assert len(ecs.updated) == 8
    assert json.loads(path.read_text())["status"] == "rolled_back"


@pytest.mark.parametrize("rollback_fails", [False, True])
def test_partial_update_failure_restores_or_records_failed_rollback(
    tmp_path: Path,
    rollback_fails: bool,
) -> None:
    ecs = FakeECS()
    original = ecs.update_service
    calls = 0

    def update(**kwargs: Any) -> None:
        nonlocal calls
        calls += 1
        if calls == 2 or (rollback_fails and calls > 2):
            raise RuntimeError("PRIVATE_SECRET_SENTINEL")
        original(**kwargs)

    ecs.update_service = update  # type: ignore[method-assign]
    path = tmp_path / "partial.json"
    with pytest.raises(RuntimeError):
        deploy(ecs, config(), manifest(), path)
    snapshot = json.loads(path.read_text())
    assert snapshot["status"] == ("rollback_failed" if rollback_fails else "rolled_back")
    assert "SENTINEL" not in path.read_text()
    if not rollback_fails:
        assert all(task == arn(service) for service, task in ecs.current.items())


def test_render_rejects_foreign_roles_plaintext_credentials_and_unsafe_containers() -> None:
    for change in ("role", "secret", "root", "paid", "socket"):
        raw = definition("api")
        if change == "role":
            raw["taskRoleArn"] = "arn:aws:iam::111111111111:role/admin"
        if change == "secret":
            raw["containerDefinitions"][0]["environment"].append(
                {"name": "LLM_API_KEY", "value": "SYNTHETIC_SECRET"}
            )
        if change == "root":
            raw["containerDefinitions"][0]["user"] = "root"
        if change == "paid":
            raw["containerDefinitions"][0]["environment"][0]["value"] = "openai"
        if change == "socket":
            raw["containerDefinitions"][0]["mountPoints"] = [
                {"containerPath": "/var/run/docker.sock"}
            ]
        with pytest.raises(ValueError):
            render(config(), raw, "api", manifest())
    with pytest.raises(ValueError):
        manifest().model_copy(update={"images": {"backend": "attacker:latest"}}).authorize(config())


def test_rollback_cannot_cross_environment_or_restore_incomplete_identity() -> None:
    ecs = FakeECS()
    previous = {s: {"task_definition": arn(s), "desired_count": 1} for s in ecs.current}
    bad = copy.deepcopy(previous)
    bad["api"]["task_definition"] = arn("api").replace("shrike-demo", "shrike-production")
    with pytest.raises(ValueError):
        restore(ecs, config(), bad)
    assert not ecs.updated
