"""Protected workflow entry point; all user input is validated data, never shell text."""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from shrike.adapters.aws import client
from shrike.deployment import DeploymentConfig, Manifest, deploy, restore


def metadata(s3: Any, bucket: str, key: str) -> dict[str, Any]:
    body = s3.get_object(Bucket=bucket, Key=key)["Body"]
    try:
        raw = body.read(1048577)
    finally:
        body.close()
    if len(raw) > 1048576:
        raise ValueError("Metadata limit")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Invalid metadata")
    return data


def main() -> int:
    snapshot_path = Path(".cache/deployment/rollback.json")
    try:
        environment, account = os.environ["RELEASE_ENVIRONMENT"], os.environ["AWS_ACCOUNT_ID"]
        commit, run_id = os.environ["RELEASE_COMMIT"], os.environ["GITHUB_RUN_ID"]
        if (
            os.environ.get("SHRIKE_DEPLOY_APPROVED") != "true"
            or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or os.environ.get("GITHUB_REF") != "refs/heads/main"
            or environment not in {"demo", "production"}
            or not re.fullmatch(r"\d{12}", account)
            or not re.fullmatch(r"[a-f0-9]{40}", commit)
            or not re.fullmatch(r"[0-9]+", run_id)
        ):
            raise ValueError("Protected manual deployment required")
        bucket = f"shrike-{environment}-assets-{account}"
        s3 = client("s3", "us-east-1")
        config = DeploymentConfig.model_validate(metadata(s3, bucket, "config/deployment.json"))
        if config.account_id != account or config.environment != environment:
            raise ValueError("Environment configuration mismatch")
        rollback = os.environ.get("ROLLBACK_KEY", "")
        ecs = client("ecs", "us-east-1")
        if rollback:
            if not re.fullmatch(r"releases/[a-f0-9]{40}/rollback-[0-9]+\.json", rollback):
                raise ValueError("Invalid rollback key")
            previous = metadata(s3, bucket, rollback)
            if (
                previous["environment"] != environment
                or previous["account_id"] != account
                or previous["commit"] != commit
            ):
                raise ValueError("Rollback identity mismatch")
            restore(ecs, config, previous["previous"])
        else:
            manifest = Manifest.model_validate(
                metadata(s3, bucket, f"releases/{commit}/manifest.json")
            )
            if manifest.commit != commit:
                raise ValueError("Release identity mismatch")
            try:
                deploy(ecs, config, manifest, snapshot_path)
            finally:
                if snapshot_path.exists():
                    s3.put_object(
                        Bucket=bucket,
                        Key=f"releases/{commit}/rollback-{run_id}.json",
                        Body=snapshot_path.read_bytes(),
                        ServerSideEncryption="AES256",
                        IfNoneMatch="*",
                    )
        print('{"deployment":"completed"}')
        return 0
    except Exception:
        print(
            "Shrike deployment refused or failed; retain the workflow rollback snapshot",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
