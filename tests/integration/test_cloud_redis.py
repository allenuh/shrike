"""Verify the proposed managed-cache ACL with actual local Celery/Kombu transport."""

import secrets
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest
import redis
from pydantic import SecretStr

from shrike.domain.queue import Envelope
from shrike_worker.celery_app import CeleryPublisher, create_app
from shrike_worker.config import QueueSettings


def test_scoped_cache_acl_allows_transport_and_denies_foreign_keys(
    queue_settings: QueueSettings,
) -> None:
    admin = redis.Redis.from_url(queue_settings.broker_url.get_secret_value())
    user, password = "shrike-" + uuid4().hex, secrets.token_urlsafe(32)
    namespace = queue_settings.namespace
    admin.execute_command(  # type: ignore[no-untyped-call]
        "ACL",
        "SETUSER",
        user,
        "on",
        ">" + password,
        "~" + namespace + ":*",
        "&" + namespace + ":*",
        "+@read",
        "+@write",
        "+@connection",
        "+@transaction",
        "+@scripting",
        "-@dangerous",
    )
    url = urlsplit(queue_settings.broker_url.get_secret_value())
    scoped_url = urlunsplit(url._replace(netloc=f"{user}:{password}@{url.hostname}:{url.port}"))
    app = create_app(queue_settings.model_copy(update={"broker_url": SecretStr(scoped_url)}))
    restricted = redis.Redis.from_url(scoped_url)
    try:
        envelope = Envelope(kind="review", record_id=uuid4(), generation=1)
        CeleryPublisher(app).publish(envelope)
        with app.connection_for_read() as connection, connection.SimpleQueue(namespace) as queue:
            message = queue.get(block=True, timeout=2)
            assert message.payload[0][0]["record_id"] == str(envelope.record_id)
            message.ack()
        with pytest.raises(redis.exceptions.NoPermissionError):
            restricted.get("foreign-namespace:private")
    finally:
        app.close()
        restricted.close()
        admin.execute_command("ACL", "DELUSER", user)  # type: ignore[no-untyped-call]
        keys = list(admin.scan_iter(match=namespace + ":*"))
        if keys:
            admin.delete(*keys)
        admin.close()
