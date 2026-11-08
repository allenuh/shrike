"""Disposable local image/TLS smoke. Never mounts a Docker socket or contacts AWS/GitHub."""

import json
import subprocess
import time
import uuid
from pathlib import Path


def docker(*args: str) -> str:
    return subprocess.run(
        ["docker", *args], check=True, capture_output=True, text=True, timeout=120
    ).stdout.strip()


def response(container: str, path: str) -> int:
    # Probe from the task network namespace: the test bridge has no Internet/host ingress.
    # Like ALB HTTPS targets, this ephemeral certificate is not identity-validated.
    code = (
        "import ssl,sys,urllib.request,urllib.error\n"
        "try:\n"
        " r=urllib.request.urlopen('https://127.0.0.1:8443'+sys.argv[1],context=ssl._create_unverified_context(),timeout=2);print(r.status)\n"
        "except urllib.error.HTTPError as e: print(e.code)\n"
    )
    return int(
        docker(
            "run",
            "--rm",
            "--network",
            "container:" + container,
            "--read-only",
            "--memory=128m",
            "--cap-drop=ALL",
            "shrike-backend:phase9",
            "python",
            "-c",
            code,
            path,
        )
    )


def main() -> int:
    prefix = "shrike-smoke-" + uuid.uuid4().hex[:12]
    names: list[str] = []
    volumes: list[str] = []
    network = False
    stage = "network"
    try:
        docker("network", "create", "--internal", prefix)
        network = True
        pg = prefix + "-pg"
        docker(
            "run",
            "-d",
            "--name",
            pg,
            "--network",
            prefix,
            "--env",
            "POSTGRES_HOST_AUTH_METHOD=trust",
            "--env",
            "POSTGRES_DB=shrike_test",
            "--tmpfs",
            "/var/lib/postgresql/data",
            Path("infra/docker/postgres-image.txt").read_text().strip(),
        )
        names.append(pg)
        deadline = time.monotonic() + 45
        while True:
            try:
                docker("exec", pg, "pg_isready", "-U", "postgres")
                break
            except subprocess.CalledProcessError:
                if time.monotonic() > deadline:
                    raise TimeoutError from None
                time.sleep(0.2)
        url = f"postgresql+psycopg://postgres@{pg}/shrike_test"
        stage = "migration"
        docker(
            "run",
            "--rm",
            "--read-only",
            "--network",
            prefix,
            "--env",
            "APP_ENV=test",
            "--env",
            "DATABASE_URL=" + url,
            "shrike-backend:phase9",
            "python",
            "-m",
            "shrike.migrate",
        )
        for service, image, upstream in (
            ("api", "shrike-backend:phase9", "8000"),
            ("web", "shrike-web:phase9", "3000"),
        ):
            stage = service + "-tls-init"
            volume = prefix + "-" + service + "-tls"
            docker("volume", "create", volume)
            volumes.append(volume)
            docker(
                "run",
                "--rm",
                "--network",
                "none",
                "--read-only",
                "--mount",
                f"type=volume,source={volume},target=/run/shrike-tls",
                "shrike-backend:phase9",
                "python",
                "-m",
                "shrike.container",
                "tls-init",
            )
            app = prefix + "-" + service
            stage = service + "-app"
            args = [
                "run",
                "-d",
                "--name",
                app,
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--memory=512m",
                "--cpus=1",
                "--network",
                prefix,
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,size=32m,uid=10001,gid=10001",
                "--env",
                "SHRIKE_WEB_MODE=demo",
                "--env",
                "APP_ENV=test",
                "--env",
                "SHRIKE_SERVICE=" + service,
                "--env",
                "DATABASE_URL=" + url,
                image,
            ]
            docker(*args)
            names.append(app)
            proxy = app + "-tls"
            stage = service + "-proxy"
            docker(
                "run",
                "-d",
                "--name",
                proxy,
                "--read-only",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--memory=64m",
                "--network",
                "container:" + app,
                "--tmpfs",
                "/tmp:rw,nosuid,nodev,size=16m,uid=10001,gid=10001",
                "--mount",
                f"type=volume,source={volume},target=/run/shrike-tls,readonly",
                "--env",
                "UPSTREAM_PORT=" + upstream,
                "shrike-tls:phase9",
            )
            names.append(proxy)
            deadline = time.monotonic() + 45
            stage = service + "-ready"
            path = "/health/ready" if service == "api" else "/api/backend/auth/session"
            while True:
                try:
                    if response(app, path) == 200:
                        break
                except Exception:
                    pass
                if time.monotonic() > deadline:
                    raise TimeoutError("Container did not become ready")
                time.sleep(0.2)
            assert response(app, "/v1/dashboard/reviews" if service == "api" else "/reviews") == (
                401 if service == "api" else 200
            )
            metadata = json.loads(docker("inspect", app))[0]
            assert metadata["Config"]["User"] == "10001:10001"
            assert metadata["HostConfig"]["ReadonlyRootfs"]
            assert all("docker.sock" not in m["Destination"] for m in metadata["Mounts"])
        print(
            '{"container_smoke":"passed","api_auth":401,"web":200,"tls":true,"non_root":true,"read_only":true}'
        )
        return 0
    except Exception as exc:
        print(
            json.dumps(
                {"container_smoke": "failed", "stage": stage, "error_type": type(exc).__name__}
            )
        )
        if isinstance(exc, subprocess.CalledProcessError):
            # These containers contain only synthetic data and no real credentials.
            print(json.dumps({"docker_error": (exc.stderr or "")[-1000:]}))
            for name in names:
                if name.endswith(("-api", "-web")):
                    logs = subprocess.run(
                        ["docker", "logs", name], capture_output=True, text=True, check=False
                    )
                    state = json.loads(docker("inspect", name))[0]["State"]
                    print(
                        json.dumps(
                            {
                                "test_container": name,
                                "state": state["Status"],
                                "exit": state["ExitCode"],
                                "logs": (logs.stdout + logs.stderr)[-3000:],
                            }
                        )
                    )
        return 1
    finally:
        for name in reversed(names):
            subprocess.run(
                ["docker", "rm", "--force", "--volumes", name],
                capture_output=True,
                timeout=30,
                check=False,
            )
        for name in volumes:
            subprocess.run(
                ["docker", "volume", "rm", name], capture_output=True, timeout=30, check=False
            )
        if network:
            subprocess.run(
                ["docker", "network", "rm", prefix], capture_output=True, timeout=30, check=False
            )


if __name__ == "__main__":
    raise SystemExit(main())
