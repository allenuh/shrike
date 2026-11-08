"""Lazy, bounded AWS SDK composition; ordinary local mode never initializes it."""

from typing import Any


def client(service: str, region: str) -> Any:
    import boto3
    from botocore.config import Config

    return boto3.client(
        service,
        region_name=region,
        config=Config(
            connect_timeout=3,
            read_timeout=5,
            retries={"total_max_attempts": 1, "mode": "standard"},
        ),
    )
