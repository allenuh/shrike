"""Operator/CI-only release of existing ECS resources. No Terraform or provisioning API."""

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from pydantic import Field, model_validator

from shrike.adapters.aws import client
from shrike.domain.review import StrictModel

SERVICES = ("api", "worker", "dispatcher", "web")
TASK_FIELDS = {
    "family",
    "taskRoleArn",
    "executionRoleArn",
    "networkMode",
    "containerDefinitions",
    "volumes",
    "placementConstraints",
    "requiresCompatibilities",
    "cpu",
    "memory",
    "runtimePlatform",
    "ephemeralStorage",
}


class DeploymentConfig(StrictModel):
    environment: str = Field(pattern=r"^(demo|production)$")
    region: str = Field(pattern=r"^us-east-1$")
    account_id: str = Field(pattern=r"^[0-9]{12}$")
    cluster: str
    subnet: str = Field(pattern=r"^subnet-[a-f0-9]{8,17}$")
    migration_security_group: str = Field(pattern=r"^sg-[a-f0-9]{8,17}$")
    repositories: dict[str, str]
    assets_bucket: str
    scanner_document: str
    scanner_document_version: str
    scanner_fleet: str
    alerts_topic: str

    @property
    def prefix(self) -> str:
        return "shrike-" + self.environment

    @model_validator(mode="after")
    def scope(self) -> "DeploymentConfig":
        if (
            self.cluster != self.prefix
            or self.assets_bucket != f"{self.prefix}-assets-{self.account_id}"
        ):
            raise ValueError("Invalid deployment scope")
        expected = {
            kind: f"{self.account_id}.dkr.ecr.{self.region}.amazonaws.com/{self.prefix}-{kind}"
            for kind in ("backend", "web", "tls", "ruff")
        }
        if self.repositories != expected:
            raise ValueError("Invalid image repositories")
        return self


class Manifest(StrictModel):
    version: int = Field(default=1, ge=1, le=1)
    commit: str = Field(pattern=r"^[a-f0-9]{40}$")
    images: dict[str, str]
    scanner_asset_key: str
    scanner_asset_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    cleanup_asset_key: str
    cleanup_asset_sha256: str = Field(pattern=r"^[A-Za-z0-9+/]{43}=$")

    def authorize(self, config: DeploymentConfig) -> None:
        if set(self.images) != set(config.repositories):
            raise ValueError("Release image set mismatch")
        for kind, uri in self.images.items():
            if not re.fullmatch(
                re.escape(config.repositories[kind]) + r"@sha256:[a-f0-9]{64}", uri
            ) or uri.endswith("0" * 64):
                raise ValueError("Release requires existing immutable images")
        if (
            self.scanner_asset_key != f"releases/{self.commit}/agent.py"
            or self.cleanup_asset_key != f"releases/{self.commit}/cleanup.zip"
        ):
            raise ValueError("Release assets must be commit-addressed")


def read_json(path: Path) -> dict[str, Any]:
    with path.open("rb") as handle:
        raw = handle.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("Metadata limit")
    result = json.loads(raw)
    if not isinstance(result, dict):
        raise ValueError("Invalid metadata")
    return result


def task_arn(config: DeploymentConfig, service: str, arn: str) -> bool:
    return bool(
        re.fullmatch(
            f"arn:aws:ecs:{config.region}:{config.account_id}:task-definition/{config.prefix}-{service}:[1-9][0-9]*",
            arn,
        )
    )


def render(
    config: DeploymentConfig, definition: dict[str, Any], service: str, manifest: Manifest
) -> dict[str, Any]:
    if definition["family"] != config.prefix + "-" + service:
        raise ValueError("Wrong task family")
    for key, suffix in (("executionRoleArn", "execution"), ("taskRoleArn", "task")):
        if (
            definition.get(key)
            != f"arn:aws:iam::{config.account_id}:role/{config.prefix}-{service}-{suffix}"
        ):
            raise ValueError("Unexpected task role")
    result: dict[str, Any] = {key: value for key, value in definition.items() if key in TASK_FIELDS}
    result = json.loads(json.dumps(result))
    allowed = {"app", "otel", "tls", "tls-init", "key-init"}
    for container in result["containerDefinitions"]:
        name = container["name"]
        if (
            name not in allowed
            or container.get("privileged")
            or not container.get("readonlyRootFilesystem")
            or container.get("user") != "10001:10001"
        ):
            raise ValueError("Unsafe container definition")
        if container.get("mountPoints") and any(
            "docker.sock" in mount["containerPath"] for mount in container["mountPoints"]
        ):
            raise ValueError("Unsafe mount")
        for secret in container.get("secrets", []):
            if not secret["valueFrom"].startswith(
                f"arn:aws:secretsmanager:{config.region}:{config.account_id}:secret:{config.prefix}/"
            ):
                raise ValueError("Foreign credential reference")
        if name == "otel":
            if not re.fullmatch(
                r"public\.ecr\.aws/aws-observability/aws-otel-collector@sha256:[a-f0-9]{64}",
                container["image"],
            ):
                raise ValueError("Unpinned collector")
        else:
            kind = (
                "tls"
                if name == "tls"
                else ("web" if service == "web" and name == "app" else "backend")
            )
            container["image"] = manifest.images[kind]
        environment = {v["name"]: v["value"] for v in container.get("environment", [])}
        if name == "app" and (
            environment.get("AI_PROVIDER") != "mock"
            or environment.get("GITHUB_PUBLISHING_ENABLED") != "false"
        ):
            raise ValueError("Deployment cannot enable paid AI or publication")
        if any(
            k in environment
            for k in (
                "LLM_API_KEY",
                "DATABASE_URL",
                "AWS_ACCESS_KEY_ID",
                "AWS_SECRET_ACCESS_KEY",
                "GITHUB_OAUTH_CLIENT_SECRET",
                "DASHBOARD_TOKEN_KEY",
            )
        ):
            raise ValueError("Plaintext credential in task environment")
    result["tags"] = [
        {"key": "Project", "value": "Shrike"},
        {"key": "Environment", "value": config.environment},
        {"key": "Commit", "value": manifest.commit},
    ]
    return result


def restore(ecs: Any, config: DeploymentConfig, previous: dict[str, Any]) -> None:
    if set(previous) != set(SERVICES):
        raise ValueError("Incomplete rollback snapshot")
    for service, item in previous.items():
        if (
            not task_arn(config, service, item["task_definition"])
            or type(item["desired_count"]) is not int
            or not 0 <= item["desired_count"] <= 2
        ):
            raise ValueError("Invalid rollback identity")
    for service in SERVICES:
        ecs.update_service(
            cluster=config.cluster,
            service=service,
            taskDefinition=previous[service]["task_definition"],
            desiredCount=previous[service]["desired_count"],
        )
    ecs.get_waiter("services_stable").wait(
        cluster=config.cluster,
        services=list(SERVICES),
        WaiterConfig={"Delay": 5, "MaxAttempts": 120},
    )
    restored = ecs.describe_services(cluster=config.cluster, services=list(SERVICES))
    if restored.get("failures") or {s["serviceName"] for s in restored.get("services", [])} != set(
        SERVICES
    ):
        raise ValueError("Rollback status unavailable")
    for service in restored["services"]:
        old = previous[service["serviceName"]]
        if (
            service["taskDefinition"] != old["task_definition"]
            or service["desiredCount"] != old["desired_count"]
        ):
            raise ValueError("Rollback did not restore prior revisions/counts")


def deploy(ecs: Any, config: DeploymentConfig, manifest: Manifest, output: Path) -> None:
    manifest.authorize(config)
    response = ecs.describe_services(cluster=config.cluster, services=list(SERVICES))
    services = response.get("services", [])
    if response.get("failures") or {s["serviceName"] for s in services} != set(SERVICES):
        raise ValueError("Existing service inventory incomplete")
    previous = {
        s["serviceName"]: {
            "task_definition": s["taskDefinition"],
            "desired_count": s["desiredCount"],
        }
        for s in services
    }
    for service, item in previous.items():
        if not task_arn(config, service, item["task_definition"]):
            raise ValueError("Unexpected previous revision")
    snapshot = {
        "version": 1,
        "environment": config.environment,
        "account_id": config.account_id,
        "commit": manifest.commit,
        "previous": previous,
        "status": "preparing",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8") as handle:
        json.dump(snapshot, handle, indent=2)
    updated = False
    try:
        migration = ecs.describe_task_definition(taskDefinition=config.prefix + "-migration")[
            "taskDefinition"
        ]
        registered = ecs.register_task_definition(
            **render(config, migration, "migration", manifest)
        )["taskDefinition"]["taskDefinitionArn"]
        task = ecs.run_task(
            cluster=config.cluster,
            taskDefinition=registered,
            launchType="FARGATE",
            count=1,
            networkConfiguration={
                "awsvpcConfiguration": {
                    "subnets": [config.subnet],
                    "securityGroups": [config.migration_security_group],
                    "assignPublicIp": "DISABLED",
                }
            },
        )
        if task.get("failures") or len(task.get("tasks", [])) != 1:
            raise ValueError("Migration did not start")
        arn = task["tasks"][0]["taskArn"]
        try:
            ecs.get_waiter("tasks_stopped").wait(
                cluster=config.cluster, tasks=[arn], WaiterConfig={"Delay": 5, "MaxAttempts": 120}
            )
        except Exception:
            ecs.stop_task(cluster=config.cluster, task=arn, reason="Shrike migration deadline")
            raise ValueError("Migration did not finish") from None
        tasks = ecs.describe_tasks(cluster=config.cluster, tasks=[arn])
        containers = tasks.get("tasks", [{}])[0].get("containers", [])
        if (
            tasks.get("failures")
            or not containers
            or any(c.get("exitCode") != 0 for c in containers)
        ):
            raise ValueError("Migration failed")
        target = {}
        for service in SERVICES:
            definition = ecs.describe_task_definition(taskDefinition=config.prefix + "-" + service)[
                "taskDefinition"
            ]
            target[service] = ecs.register_task_definition(
                **render(config, definition, service, manifest)
            )["taskDefinition"]["taskDefinitionArn"]
        for service in SERVICES:
            updated = True
            ecs.update_service(
                cluster=config.cluster,
                service=service,
                taskDefinition=target[service],
                desiredCount=1,
            )
        ecs.get_waiter("services_stable").wait(
            cluster=config.cluster,
            services=list(SERVICES),
            WaiterConfig={"Delay": 5, "MaxAttempts": 120},
        )
        result = ecs.describe_services(cluster=config.cluster, services=list(SERVICES))
        if result.get("failures") or {s["serviceName"] for s in result.get("services", [])} != set(
            SERVICES
        ):
            raise ValueError("Deployment status unavailable")
        for service in result["services"]:
            primary = [d for d in service["deployments"] if d["status"] == "PRIMARY"]
            if (
                service["taskDefinition"] != target[service["serviceName"]]
                or service["runningCount"] < 1
                or len(primary) != 1
                or primary[0].get("rolloutState") != "COMPLETED"
            ):
                raise ValueError("Release rolled back or is unhealthy")
        snapshot.update(status="deployed", target=target)
    except Exception:
        snapshot["status"] = "failed_before_service_update"
        if updated:
            snapshot["status"] = "rollback_failed"
            restore(ecs, config, previous)
            snapshot["status"] = "rolled_back"
        raise
    finally:
        output.write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Release existing Shrike ECS services; never provisions infrastructure"
    )
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--rollback", type=Path)
    parser.add_argument("--deploy", action="store_true")
    args = parser.parse_args()
    try:
        config = DeploymentConfig.model_validate(read_json(args.config))
        manifest = Manifest.model_validate(read_json(args.manifest)) if args.manifest else None
        if manifest:
            manifest.authorize(config)
        if not args.deploy:
            print('{"deployment":"report_only"}')
            return 0
        if os.environ.get("SHRIKE_DEPLOY_APPROVED") != "true":
            raise ValueError("Explicit deployment approval required")
        ecs = client("ecs", config.region)
        if args.rollback:
            snapshot = read_json(args.rollback)
            if (
                snapshot["environment"] != config.environment
                or snapshot["account_id"] != config.account_id
            ):
                raise ValueError("Rollback scope mismatch")
            restore(ecs, config, snapshot["previous"])
        elif manifest and args.output:
            deploy(ecs, config, manifest, args.output)
        else:
            raise ValueError("Release metadata required")
        print('{"deployment":"completed"}')
        return 0
    except Exception:
        print(
            "Shrike deployment refused or failed; inspect the content-free snapshot",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
