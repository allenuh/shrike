"""Short-lived ElastiCache credentials; no static AWS/cache passwords."""

from typing import Any
from urllib.parse import urlencode

from redis.credentials import CredentialProvider


class ElastiCacheCredentials(CredentialProvider):
    def __init__(
        self, region: str, replication_group: str, user: str, *, session: Any = None
    ) -> None:
        self.region, self.group, self.user, self.session = region, replication_group, user, session

    def get_credentials(self) -> tuple[str, str]:
        # Construct after prefork, refresh ECS/instance role credentials through the SDK.
        import botocore.session
        from botocore.auth import SigV4QueryAuth
        from botocore.awsrequest import AWSRequest

        session = self.session or botocore.session.get_session()
        credentials = session.get_credentials()
        if credentials is None:
            raise ValueError("Cache role credentials unavailable")
        request = AWSRequest(
            method="GET",
            url="https://"
            + self.group
            + "/?"
            + urlencode(
                {
                    "Action": "connect",
                    "User": self.user,
                }
            ),
        )
        SigV4QueryAuth(
            credentials.get_frozen_credentials(), "elasticache", self.region, expires=900
        ).add_auth(request)
        return self.user, str(request.url).removeprefix("https://")
