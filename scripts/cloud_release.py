"""Explicit protected-CI publishing of trusted Shrike artifacts; not analyzed source."""

import argparse
import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

from shrike.adapters.aws import client
from shrike.deployment import Manifest

RUFF = (
    "ghcr.io/astral-sh/ruff@sha256:c4b7e7a87e4b07d66b569dd2e6b2ce5a25e38be91dd664dc49b9882be27acd9b"
)


def publish(ecr: Any, s3: Any, account: str, environment: str, commit: str, output: Path) -> None:
    if (
        not re.fullmatch(r"[0-9]{12}", account)
        or environment not in {"demo", "production"}
        or not re.fullmatch(r"[a-f0-9]{40}", commit)
    ):
        raise ValueError("Invalid publication identity")
    prefix = "shrike-" + environment
    images = {}
    for kind in ("backend", "web", "tls", "ruff"):
        repository = prefix + "-" + kind
        uri = f"{account}.dkr.ecr.us-east-1.amazonaws.com/{repository}"
        try:
            ecr.describe_images(repositoryName=repository, imageIds=[{"imageTag": commit}])
            # Never silently overwrite/reuse a partially published immutable release.
            raise ValueError(
                "Release tag exists; use its retained manifest or investigate partial publishing"
            )
        except Exception as exc:
            if (
                getattr(exc, "response", {}).get("Error", {}).get("Code")
                != "ImageNotFoundException"
            ):
                raise
        if kind == "ruff":
            subprocess.run(["docker", "pull", "--platform=linux/amd64", RUFF], check=True)
            subprocess.run(["docker", "tag", RUFF, uri + ":" + commit], check=True)
        else:
            subprocess.run(
                [
                    "docker",
                    "build",
                    "--platform=linux/amd64",
                    "--file",
                    f"infra/docker/{kind}.Dockerfile",
                    "--tag",
                    uri + ":" + commit,
                    ".",
                ],
                check=True,
            )
        subprocess.run(["docker", "push", uri + ":" + commit], check=True)
        digest = ecr.describe_images(repositoryName=repository, imageIds=[{"imageTag": commit}])[
            "imageDetails"
        ][0]["imageDigest"]
        if not re.fullmatch(r"sha256:[a-f0-9]{64}", digest):
            raise ValueError("Invalid registry digest")
        images[kind] = uri + "@" + digest
    bucket = f"{prefix}-assets-{account}"
    agent = Path("infra/scanner/agent.py").read_bytes()
    with tempfile.TemporaryDirectory(prefix="shrike-release-") as temporary:
        directory = Path(temporary)
        subprocess.run(
            [
                "uv",
                "pip",
                "install",
                "--require-hashes",
                "--no-deps",
                "--only-binary=:all:",
                "--target",
                str(directory / "lambda"),
                "-r",
                "infra/scanner/requirements.lock",
            ],
            check=True,
        )
        archive_path = directory / "cleanup.zip"
        with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write("infra/scanner/cleanup.py", "cleanup.py")
            for file in sorted((directory / "lambda").rglob("*")):
                if file.is_file() and "__pycache__" not in file.parts:
                    archive.write(file, file.relative_to(directory / "lambda").as_posix())
        cleanup = archive_path.read_bytes()
    agent_key, cleanup_key = f"releases/{commit}/agent.py", f"releases/{commit}/cleanup.zip"
    for key, content in ((agent_key, agent), (cleanup_key, cleanup)):
        s3.put_object(
            Bucket=bucket, Key=key, Body=content, ServerSideEncryption="AES256", IfNoneMatch="*"
        )
    manifest = Manifest(
        commit=commit,
        images=images,
        scanner_asset_key=agent_key,
        scanner_asset_sha256=hashlib.sha256(agent).hexdigest(),
        cleanup_asset_key=cleanup_key,
        cleanup_asset_sha256=base64.b64encode(hashlib.sha256(cleanup).digest()).decode(),
    )
    body = manifest.model_dump_json(indent=2).encode()
    s3.put_object(
        Bucket=bucket,
        Key=f"releases/{commit}/manifest.json",
        Body=body,
        ServerSideEncryption="AES256",
        IfNoneMatch="*",
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as handle:
        handle.write(body)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account", required=True)
    parser.add_argument("--environment", choices=["demo", "production"], required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (
        os.environ.get("SHRIKE_PUBLISH_APPROVED") != "true"
        or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
        or os.environ.get("GITHUB_REF") != "refs/heads/main"
    ):
        print(
            "Shrike cloud publication requires a protected manual main-branch workflow",
            file=sys.stderr,
        )
        return 2
    try:
        publish(
            client("ecr", "us-east-1"),
            client("s3", "us-east-1"),
            args.account,
            args.environment,
            args.commit,
            args.output,
        )
        return 0
    except Exception:
        print(
            "Shrike artifact publication failed; retain partial immutable tags for investigation",
            file=sys.stderr,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
