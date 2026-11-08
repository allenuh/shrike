from typing import Literal
from urllib.parse import unquote, urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class QueueSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=None, populate_by_name=True, hide_input_in_errors=True, extra="ignore"
    )
    broker_url: SecretStr = Field(validation_alias="CELERY_BROKER_URL")
    broker_auth: Literal["password", "iam"] = Field(
        default="password", validation_alias="BROKER_AUTH"
    )
    cache_user: str = Field(default="", validation_alias="CACHE_IAM_USER")
    cache_group: str = Field(default="", validation_alias="CACHE_REPLICATION_GROUP")
    aws_region: str = Field(default="us-east-1", validation_alias="AWS_REGION")
    namespace: str = Field(
        default="shrike", pattern=r"^[a-z][a-z0-9-]{0,40}$", validation_alias="QUEUE_NAMESPACE"
    )
    repository_limit: int = Field(
        default=1, ge=1, le=2, validation_alias="REVIEW_MAX_PER_REPOSITORY"
    )
    lease_seconds: int = Field(default=240, ge=210, le=600, validation_alias="REVIEW_LEASE_SECONDS")
    deadline_seconds: int = Field(
        default=180, ge=1, le=180, validation_alias="REVIEW_TIMEOUT_SECONDS"
    )
    retry_base_seconds: float = Field(
        default=5, ge=1, le=60, validation_alias="REVIEW_RETRY_BASE_SECONDS"
    )
    provider_rpm: int = Field(
        default=60, ge=1, le=6000, validation_alias="WORKER_PROVIDER_REQUESTS_PER_MINUTE"
    )
    concurrency: int = Field(default=2, ge=1, le=2, validation_alias="REVIEW_MAX_CONCURRENCY")

    @model_validator(mode="after")
    def validate_broker(self) -> "QueueSettings":
        try:
            url = urlsplit(self.broker_url.get_secret_value())
            if (
                url.scheme not in {"redis", "rediss"}
                or not url.hostname
                or url.query
                or url.fragment
                or not url.path[1:].isdigit()
                or not 0 <= int(url.path[1:]) <= 15
                or (self.broker_auth == "password" and len(unquote(url.password or "")) < 32)
                or "<" in self.broker_url.get_secret_value()
            ):
                raise ValueError
            _ = url.port
            if self.broker_auth == "iam":
                import re

                if not (
                    url.scheme == "rediss"
                    and not url.username
                    and not url.password
                    and url.hostname.endswith(".cache.amazonaws.com")
                    and url.path == "/0"
                    and re.fullmatch(r"shrike-[a-z0-9-]{1,60}", self.cache_user)
                    and re.fullmatch(r"shrike-[a-z0-9-]{1,60}", self.cache_group)
                    and re.fullmatch(r"[a-z]{2}-[a-z]+-\d", self.aws_region)
                ):
                    raise ValueError
        except ValueError:
            raise ValueError("Queue requires an explicit authenticated Redis URL") from None
        return self
