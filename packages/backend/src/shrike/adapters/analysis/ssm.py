"""Fargate-side Analyzer: source never enters SSM command parameters or operational logs."""

import hashlib
import json
import time
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from shrike.adapters.analysis.ruff import RULES, RuffAnalyzer
from shrike.adapters.aws import client
from shrike.cloud_config import CloudSettings
from shrike.domain.review import Candidate, ReviewError, SelectedFile


class SsmRuffAnalyzer:
    version = RuffAnalyzer.version

    def __init__(
        self, config: CloudSettings, *, timeout: float = 30, s3: Any = None, ssm: Any = None
    ) -> None:
        self.config, self.timeout = config, min(30, timeout)
        self.s3 = s3 if s3 is not None else client("s3", config.region)
        self.ssm = ssm if ssm is not None else client("ssm", config.region)

    def with_timeout(self, seconds: float) -> "SsmRuffAnalyzer":
        return SsmRuffAnalyzer(
            self.config, timeout=min(seconds, self.timeout), s3=self.s3, ssm=self.ssm
        )

    def analyze(self, file: SelectedFile) -> tuple[Candidate, ...]:
        if len(file.content.encode()) > 204800 or self.timeout <= 0:
            raise ReviewError("scanner_input_limit")
        job = str(uuid4())
        prefix = f"scans/{job}/"
        source_digest = hashlib.sha256(file.content.encode()).hexdigest()
        expires = datetime.now(UTC).timestamp() + self.timeout
        body = json.dumps(
            {
                "version": 1,
                "job_id": job,
                "expires_at": expires,
                "sha256": source_digest,
                "content": file.content,
            }
        ).encode()
        stop = time.monotonic() + self.timeout
        command = instance = None
        try:
            instances = self.ssm.describe_instance_information(
                Filters=[{"Key": "tag:ShrikeScanner", "Values": [self.config.fleet]}]
            )["InstanceInformationList"]
            online = [i["InstanceId"] for i in instances if i["PingStatus"] == "Online"]
            if len(online) != 1:
                raise ReviewError(
                    "scanner_unavailable", retry_at=datetime.now(UTC) + timedelta(seconds=60)
                )
            instance = online[0]
            self.s3.put_object(
                Bucket=self.config.bucket,
                Key=prefix + "input.json",
                Body=body,
                ServerSideEncryption="AES256",
                Metadata={"expires-at": str(expires)},
            )
            command = self.ssm.send_command(
                InstanceIds=[instance],
                DocumentName=self.config.document,
                DocumentVersion=self.config.document_version,
                Parameters={"JobId": [job]},
                TimeoutSeconds=30,
                CloudWatchOutputConfig={"CloudWatchOutputEnabled": False},
            )["Command"]["CommandId"]
            while time.monotonic() < stop:
                try:
                    response = self.ssm.get_command_invocation(
                        CommandId=command, InstanceId=instance
                    )
                except Exception as exc:
                    # SSM is eventually consistent. Only this fixed service code is retryable.
                    if (
                        getattr(exc, "response", {}).get("Error", {}).get("Code")
                        == "InvocationDoesNotExist"
                    ):
                        time.sleep(min(0.2, max(0, stop - time.monotonic())))
                        continue
                    raise
                if response["Status"] == "Success":
                    result = self.s3.get_object(
                        Bucket=self.config.bucket, Key=prefix + "output.json"
                    )
                    stream = result["Body"]
                    try:
                        raw = stream.read(65537)
                    finally:
                        stream.close()
                    if len(raw) > 65536 or time.monotonic() >= stop:
                        raise ReviewError("scanner_failed")
                    data = json.loads(raw)
                    if (
                        set(data) != {"version", "job_id", "sha256", "analyzer", "findings"}
                        or type(data["version"]) is not int
                        or data["version"] != 1
                        or data["job_id"] != job
                        or data["sha256"] != source_digest
                        or data["analyzer"] != self.version
                        or not isinstance(data["findings"], list)
                        or len(data["findings"]) > 1000
                    ):
                        raise ReviewError("scanner_invalid_output")
                    findings = []
                    lines = file.content.splitlines()
                    for item in data["findings"]:
                        if set(item) != {"rule", "line"} or item["rule"] not in RULES:
                            raise ReviewError("scanner_invalid_output")
                        line = item["line"]
                        if type(line) is not int or not 1 <= line <= len(lines):
                            raise ReviewError("scanner_invalid_location")
                        if line not in file.changed_lines:
                            continue
                        problem, suggestion = RULES[item["rule"]]
                        findings.append(
                            Candidate(
                                category="correctness",
                                severity="medium",
                                confidence=0.95,
                                path=file.path,
                                line=line,
                                rule=item["rule"],
                                problem=problem,
                                suggestion=suggestion,
                                evidence=lines[line - 1][:500],
                            )
                        )
                    return tuple(findings)
                if response["Status"] not in {"Pending", "InProgress", "Delayed"}:
                    raise ReviewError("scanner_failed")
                time.sleep(min(0.2, max(0, stop - time.monotonic())))
            raise ReviewError("scanner_failed")
        except ReviewError:
            raise
        except Exception as exc:
            if getattr(exc, "response", {}).get("Error", {}).get("Code") in {
                "AccessDenied",
                "AccessDeniedException",
                "UnauthorizedOperation",
            }:
                raise ReviewError("scanner_access_denied") from None
            raise ReviewError("scanner_failed") from None
        finally:
            if command and instance:
                with suppress(Exception):
                    self.ssm.cancel_command(CommandId=command, InstanceIds=[instance])
            for name in ("input.json", "output.json"):
                with suppress(Exception):
                    self.s3.delete_object(Bucket=self.config.bucket, Key=prefix + name)
