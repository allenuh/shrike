"""Start the exact read-only telemetry sidecar without network access or AWS credentials."""

import json
import subprocess
import tempfile
import time
from pathlib import Path
from uuid import uuid4

IMAGE = (
    "public.ecr.aws/aws-observability/aws-otel-collector@sha256:"
    "955e240b27d7fd3c7995fd937db4b963975948eb553f656d8c37a564e5b5e07d"
)


def main() -> None:
    name = "shrike-collector-check-" + uuid4().hex
    created = False
    with tempfile.TemporaryDirectory(prefix="shrike-collector-") as directory:
        config = Path(directory) / "collector.yaml"
        config.write_text(
            Path("infra/terraform/modules/runtime/collector.yaml.tftpl")
            .read_text()
            .replace("${region}", "us-east-1")
            .replace("${log_group}", "/shrike/local/otel")
        )
        try:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--detach",
                    "--name",
                    name,
                    "--network=none",
                    "--read-only",
                    "--user=10001:10001",
                    "--memory=128m",
                    "--cap-drop=ALL",
                    "--env=AWS_EC2_METADATA_DISABLED=true",
                    "--mount",
                    f"type=bind,source={config.resolve()},target=/etc/shrike.yaml,readonly",
                    IMAGE,
                    "--config=/etc/shrike.yaml",
                ],
                check=True,
                capture_output=True,
                timeout=60,
            )
            created = True
            deadline = time.monotonic() + 30
            probe = (
                "import urllib.request; "
                "r=urllib.request.urlopen(urllib.request.Request("
                "'http://127.0.0.1:4318/v1/traces',data=b'',"
                "headers={'Content-Type':'application/x-protobuf'}),timeout=2); "
                "assert r.status==200"
            )
            while True:
                ready = subprocess.run(
                    [
                        "docker",
                        "run",
                        "--rm",
                        "--network=container:" + name,
                        "--read-only",
                        "--cap-drop=ALL",
                        "--memory=128m",
                        "shrike-backend:phase9",
                        "python",
                        "-c",
                        probe,
                    ],
                    capture_output=True,
                    check=False,
                    timeout=10,
                )
                if ready.returncode == 0:
                    break
                if time.monotonic() >= deadline:
                    raise ValueError("Collector OTLP receiver did not become ready")
                time.sleep(0.2)
            running = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.Running}}", name],
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if running.stdout.strip() != "true":
                raise ValueError("Collector failed startup")
            subprocess.run(
                ["docker", "stop", "--timeout=20", name],
                check=True,
                capture_output=True,
                timeout=25,
            )
            status = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.ExitCode}}", name],
                check=True,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if status.stdout.strip() != "0":
                # This task-owned container has only the public config and no credentials/input.
                diagnostic = subprocess.run(
                    ["docker", "logs", "--tail=40", name],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                print(diagnostic.stdout + diagnostic.stderr)
                raise ValueError("Collector failed shutdown: exit " + status.stdout.strip())
            print(json.dumps({"collector_start_stop": "passed", "network": "none"}))
        finally:
            if created:
                subprocess.run(
                    ["docker", "rm", "--force", name],
                    check=False,
                    capture_output=True,
                    timeout=15,
                )


if __name__ == "__main__":
    main()
