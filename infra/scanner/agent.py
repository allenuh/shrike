"""Trusted EC2 host entry point. SSM supplies one UUID; source is stdin data only.

Uses only the host Python standard library, Docker and AWS CLI. No backend or
repository dependencies are installed on behalf of analyzed code.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MAX_INPUT = 1500000
RULES = {"F821", "F823", "F601", "F602", "F631", "B006", "B012"}


def aws(*args: str, stdin: bytes | None = None, timeout: float = 10) -> bytes:
    import resource

    def limits() -> None:
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_INPUT + 1, MAX_INPUT + 1))

    with tempfile.TemporaryFile() as output:
        subprocess.run(
            ["aws", *args, "--no-cli-pager"],
            input=stdin,
            stdout=output,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=True,
            preexec_fn=limits,
        )
        output.seek(0)
        content = output.read(MAX_INPUT + 1)
    if len(content) > MAX_INPUT:
        raise ValueError("Bound exceeded")
    return content


def run(job: str, config: dict[str, str]) -> None:
    if not re.fullmatch(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", job):
        raise ValueError("Invalid job")
    bucket, prefix = config["bucket"], "scans/" + job + "/"
    region, image = config["region"], config["image"]
    if not re.fullmatch(
        r"\d{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/shrike-[a-z0-9-]+@sha256:[a-f0-9]{64}", image
    ):
        raise ValueError("Unpinned scanner")
    # Host-level flock survives neither process death nor reboot; at most two scans.
    import fcntl

    slots = Path("/run/shrike-scanner")
    slots.mkdir(mode=0o700, exist_ok=True)
    job_lock = (slots / job).open("a")
    try:
        fcntl.flock(job_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        job_lock.close()
        raise ValueError("Duplicate scanner job active") from None
    lock = None
    deadline = time.monotonic() + 30
    while lock is None and time.monotonic() < deadline:
        for number in range(2):
            candidate = (slots / f"slot-{number}").open("a")
            try:
                fcntl.flock(candidate, fcntl.LOCK_EX | fcntl.LOCK_NB)
                lock = candidate
                break
            except BlockingIOError:
                candidate.close()
        if lock is None:
            time.sleep(0.1)
    if lock is None:
        job_lock.close()
        raise TimeoutError("Scanner capacity unavailable")
    name = "shrike-scan-" + job
    try:
        raw = aws(
            "s3",
            "cp",
            f"s3://{bucket}/{prefix}input.json",
            "-",
            "--region",
            region,
            "--only-show-errors",
        )
        data = json.loads(raw)
        if set(data) != {"version", "job_id", "expires_at", "sha256", "content"}:
            raise ValueError("Invalid input")
        if (
            type(data["expires_at"]) not in (int, float)
            or not math.isfinite(data["expires_at"])
            or type(data["version"]) is not int
            or not isinstance(data["content"], str)
        ):
            raise ValueError("Invalid input types")
        source = data["content"].encode()
        now = time.time()
        remaining = min(30, data["expires_at"] - now, deadline - time.monotonic())
        if (
            data["version"] != 1
            or data["job_id"] != job
            or len(source) > 204800
            or remaining <= 0
            or data["expires_at"] > now + 35
            or hashlib.sha256(source).hexdigest() != data["sha256"]
        ):
            raise ValueError("Expired or invalid input")
        # No source, credentials, environment or host files reach the scan container.
        args = [
            "docker",
            "run",
            "--rm",
            "--pull=never",
            "--name",
            name,
            "--label",
            "shrike.scan=true",
            "--label",
            "shrike.fleet=" + config["fleet"],
            "--label",
            "shrike.expires=" + str(data["expires_at"]),
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges",
            "--user=65534:65534",
            "--pids-limit=32",
            "--memory=128m",
            "--memory-swap=128m",
            "--cpus=1",
            "--ulimit",
            "nofile=64:64",
            "--log-driver=none",
            "-i",
            image,
            "check",
            "--isolated",
            "--ignore-noqa",
            "--no-cache",
            "--output-format=json",
            "--target-version=py312",
            "--select",
            ",".join(sorted(RULES)),
            "--stdin-filename",
            "input.py",
            "-",
        ]
        # OS file limit bounds parser output even if a compromised process writes endlessly.
        import resource

        def limits() -> None:
            resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))

        with tempfile.TemporaryFile() as output:
            result = subprocess.run(
                args,
                input=source,
                stdout=output,
                stderr=subprocess.DEVNULL,
                timeout=remaining,
                check=False,
                preexec_fn=limits,
            )
            output.seek(0)
            raw_output = output.read(262145)
        if (
            result.returncode not in (0, 1)
            or len(raw_output) > 262144
            or time.time() >= data["expires_at"]
        ):
            raise ValueError("Scanner failed")
        findings = json.loads(raw_output)
        if not isinstance(findings, list) or len(findings) > 1000:
            raise ValueError("Invalid result")
        result_body = []
        for item in findings:
            line = item["location"]["row"]
            if (
                item["code"] not in RULES
                or type(line) is not int
                or not 1 <= line <= len(source.splitlines())
            ):
                raise ValueError("Invalid finding")
            result_body.append({"rule": item["code"], "line": line})
        body = json.dumps(
            {
                "version": 1,
                "job_id": job,
                "sha256": data["sha256"],
                "analyzer": "ruff-0.17.4-policy-v1",
                "findings": result_body,
            }
        ).encode()
        if len(body) > 65536:
            raise ValueError("Result limit")
        aws(
            "s3",
            "cp",
            "-",
            f"s3://{bucket}/{prefix}output.json",
            "--region",
            region,
            "--sse",
            "AES256",
            "--metadata",
            "expires-at=" + str(data["expires_at"]),
            "--only-show-errors",
            stdin=body,
        )
    finally:
        subprocess.run(
            ["docker", "rm", "--force", name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
        try:
            aws(
                "s3",
                "rm",
                f"s3://{bucket}/{prefix}input.json",
                "--region",
                region,
                "--only-show-errors",
            )
        finally:
            lock.close()
            job_lock.close()
            (slots / job).unlink(missing_ok=True)


def cleanup_containers(fleet: str) -> None:
    if not re.fullmatch(r"shrike-[a-z0-9-]{1,40}", fleet):
        raise ValueError("Invalid fleet")
    listing = (
        subprocess.run(
            [
                "docker",
                "ps",
                "-aq",
                "--no-trunc",
                "--filter",
                "label=shrike.scan=true",
                "--filter",
                "label=shrike.fleet=" + fleet,
            ],
            capture_output=True,
            timeout=5,
            check=True,
        )
        .stdout.decode()
        .splitlines()
    )
    for identifier in listing[:20]:
        if not re.fullmatch(r"[a-f0-9]{64}", identifier):
            raise ValueError("Invalid container identity")
        info = subprocess.run(
            ["docker", "inspect", identifier], capture_output=True, timeout=5, check=True
        )
        labels = json.loads(info.stdout)[0]["Config"]["Labels"]
        expires = float(labels.get("shrike.expires", "inf"))
        if (
            labels.get("shrike.scan") == "true"
            and labels.get("shrike.fleet") == fleet
            and math.isfinite(expires)
            and expires < time.time()
        ):
            subprocess.run(
                ["docker", "rm", "--force", identifier], capture_output=True, timeout=10, check=True
            )


if __name__ == "__main__":
    try:
        config_path = Path("/etc/shrike/scanner.json")
        config = json.loads(config_path.read_text())
        if sys.argv[1:] == ["--cleanup"]:
            cleanup_containers(config["fleet"])
        else:
            run(os.environ.get("SSM_JobId", ""), config)  # noqa: SIM112 -- SSM preserves parameter case.
    except Exception:
        # SSM output may be retained by AWS. Never emit source, command output or exceptions.
        print("Shrike scanner failed", file=sys.stderr)
        sys.exit(1)
