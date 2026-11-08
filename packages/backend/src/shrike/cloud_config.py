"""Explicit opt-in cloud composition. No credentials or account discovery at import."""

from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CloudSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, populate_by_name=True, extra="ignore")
    scanner: Literal["docker", "ssm"] = Field(default="docker", validation_alias="SCANNER_BACKEND")
    region: str = Field(
        default="us-east-1", pattern=r"^[a-z]{2}-[a-z]+-\d$", validation_alias="AWS_REGION"
    )
    bucket: str = Field(default="", validation_alias="SCANNER_BUCKET")
    document: str = Field(default="", validation_alias="SCANNER_DOCUMENT_ARN")
    document_version: str = Field(default="", validation_alias="SCANNER_DOCUMENT_VERSION")
    fleet: str = Field(default="", validation_alias="SCANNER_FLEET")

    @model_validator(mode="after")
    def configured(self) -> "CloudSettings":
        import re

        if self.scanner == "ssm" and not (
            re.fullmatch(r"[a-z0-9][a-z0-9.-]{2,62}", self.bucket)
            and re.fullmatch(
                r"arn:aws:ssm:" + re.escape(self.region) + r":\d{12}:document/shrike-[a-z0-9-]+",
                self.document,
            )
            and re.fullmatch(r"[1-9][0-9]*", self.document_version)
            and re.fullmatch(r"shrike-[a-z0-9-]{1,40}", self.fleet)
        ):
            raise ValueError("Cloud scanner requires a fixed bucket/document version/fleet")
        return self
