"""Opt-in, content-free OTel. Never auto-instrument HTTP/SQL/SDK payloads."""

import os
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from typing import Any

_lock = threading.Lock()
_pid: int | None = None
_tracer: Any = None
_meter: Any = None
_service = ""
_deployment = "local"
_stop: threading.Event | None = None
_trace_provider: Any = None
_meter_provider: Any = None
ALLOWED_SERVICES = {"api", "web", "worker", "dispatcher", "scanner"}
ALLOWED_STAGES = {"http", "ingestion", "review", "scan", "dispatch", "heartbeat", "queue"}
ALLOWED_OUTCOMES = {"ok", "error", "completed", "failed", "canceled", "pending", "running"}


def configure(service: str) -> None:
    global _pid, _tracer, _meter, _service, _deployment, _trace_provider, _meter_provider
    if os.environ.get("SHRIKE_OTEL_ENABLED") != "true":
        return
    if service not in ALLOWED_SERVICES:
        raise ValueError("Unknown telemetry service")
    with _lock:
        if _pid == os.getpid():
            return
        from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

        # Fixed loopback collector: env/requests cannot redirect private telemetry.
        resource = Resource({"service.name": "shrike-" + service})
        tracer = TracerProvider(resource=resource, sampler=TraceIdRatioBased(0.05))
        tracer.add_span_processor(
            BatchSpanProcessor(
                OTLPSpanExporter(endpoint="http://127.0.0.1:4318/v1/traces", timeout=1),
                max_queue_size=256,
                max_export_batch_size=32,
                schedule_delay_millis=5000,
            )
        )
        meter = MeterProvider(
            resource=resource,
            metric_readers=[
                PeriodicExportingMetricReader(
                    OTLPMetricExporter(endpoint="http://127.0.0.1:4318/v1/metrics", timeout=1),
                    export_interval_millis=30000,
                    export_timeout_millis=1000,
                )
            ],
        )
        _tracer, _meter = tracer.get_tracer("shrike"), meter.get_meter("shrike")
        _trace_provider, _meter_provider = tracer, meter
        _pid = os.getpid()
        _service = service
        configured_deployment = os.environ.get("SHRIKE_DEPLOYMENT_NAME", "local")
        _deployment = (
            configured_deployment
            if configured_deployment in {"shrike-demo", "shrike-production"}
            else "local"
        )


def record(
    stage: str, outcome: str, seconds: float = 0, value: int = 1, *, correlation: str | None = None
) -> None:
    if stage not in ALLOWED_STAGES or outcome not in ALLOWED_OUTCOMES:
        return
    if _pid != os.getpid() or _tracer is None or _meter is None:
        return
    attributes = {
        "stage": stage,
        "outcome": outcome,
        "service": _service,
        "deployment": _deployment,
    }
    span_attributes = dict(attributes)
    if correlation is not None:
        from uuid import UUID

        with suppress(ValueError):
            span_attributes["shrike.request_id"] = str(UUID(correlation))
    # No exception recording, links, raw status text, URL, path or external baggage.
    with _tracer.start_as_current_span(
        stage, attributes=span_attributes, record_exception=False, set_status_on_exception=False
    ):
        pass
    _meter.create_counter("shrike.events", unit="1").add(max(0, value), attributes)
    _meter.create_histogram("shrike.duration", unit="s").record(max(0.0, seconds), attributes)


def gauge(name: str, value: float) -> None:
    if (
        name not in {"queue_pending", "queue_oldest_age_seconds"}
        or _pid != os.getpid()
        or _meter is None
    ):
        return
    _meter.create_gauge("shrike." + name).set(
        max(0, value), {"service": _service, "deployment": _deployment}
    )


@contextmanager
def operation(service: str, stage: str, *, correlation: str | None = None) -> Iterator[None]:
    configure(service)
    start = time.monotonic()
    try:
        yield
    except Exception:
        record(stage, "error", time.monotonic() - start, correlation=correlation)
        raise
    else:
        record(stage, "ok", time.monotonic() - start, correlation=correlation)


def shutdown() -> None:
    global _pid, _tracer, _meter, _trace_provider, _meter_provider, _stop, _service, _deployment
    if _stop is not None:
        _stop.set()
        _stop = None
    for provider in (_trace_provider, _meter_provider):
        if provider is not None:
            with suppress(Exception):
                provider.force_flush(timeout_millis=1000)
            with suppress(Exception):
                provider.shutdown()
    _pid = _tracer = _meter = _trace_provider = _meter_provider = None
    _service, _deployment = "", "local"


def heartbeat(service: str) -> None:
    global _stop
    configure(service)
    if (_tracer is None and os.environ.get("SHRIKE_HEALTH_ENABLED") != "true") or _stop is not None:
        return
    _stop = threading.Event()
    stop = _stop

    def run() -> None:
        from pathlib import Path

        while True:
            if os.environ.get("SHRIKE_HEALTH_ENABLED") == "true":
                path = Path("/run/shrike-health/heartbeat")
                path.write_text(str(time.time()))
            record("heartbeat", "ok")
            if stop.wait(30):
                return

    threading.Thread(target=run, daemon=True).start()
