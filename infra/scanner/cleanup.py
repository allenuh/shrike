"""Bounded scheduled cleanup of only the deployment's private scanner objects."""

import os
import time
from typing import Any


def clean(s3: Any, bucket: str, now: float) -> int:
    removed = 0
    page = s3.list_objects_v2(Bucket=bucket, Prefix="scans/", MaxKeys=1000)
    for item in page.get("Contents", []):
        key = item["Key"]
        import re

        if not re.fullmatch(r"scans/[a-f0-9-]{36}/(?:input|output)\.json", key):
            continue
        info = s3.head_object(Bucket=bucket, Key=key)
        try:
            expired = float(info.get("Metadata", {}).get("expires-at", "0")) < now
        except ValueError:
            expired = True
        if expired:
            s3.delete_object(Bucket=bucket, Key=key)
            removed += 1
    if page.get("IsTruncated"):
        raise RuntimeError("Scanner cleanup backlog exceeded one bounded batch")
    return removed


def handler(event: Any, context: Any) -> dict[str, int]:
    import boto3
    from botocore.config import Config

    s3 = boto3.client(
        "s3", config=Config(connect_timeout=3, read_timeout=5, retries={"total_max_attempts": 1})
    )
    return {"removed": clean(s3, os.environ["SCANNER_BUCKET"], time.time())}
