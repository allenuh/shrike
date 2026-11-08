"""Exercise real SDK protobuf export to a task-owned loopback sink, never AWS."""

import gzip
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from google.protobuf.json_format import MessageToDict  # type: ignore[import-untyped]
from opentelemetry.exporter.otlp.proto.http import metric_exporter, trace_exporter
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.sdk.trace import sampling

from shrike import observability


def test_real_telemetry_export_contains_only_allowlisted_metadata(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    received: list[tuple[str, bytes]] = []

    class Sink(BaseHTTPRequestHandler):
        def log_message(self, *args: Any) -> None:
            pass

        def do_POST(self) -> None:
            size = int(self.headers["Content-Length"])
            assert size < 65536
            body = self.rfile.read(size)
            if self.headers.get("Content-Encoding") == "gzip":
                body = gzip.decompress(body)
            received.append((self.path, body))
            self.send_response(200)
            self.end_headers()

    with ThreadingHTTPServer(("127.0.0.1", 0), Sink) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        spans, metrics = trace_exporter.OTLPSpanExporter, metric_exporter.OTLPMetricExporter

        def trace_sink(**kwargs: Any) -> Any:
            assert kwargs["endpoint"] == "http://127.0.0.1:4318/v1/traces"
            return spans(**(kwargs | {"endpoint": base + "/v1/traces"}))

        def metric_sink(**kwargs: Any) -> Any:
            assert kwargs["endpoint"] == "http://127.0.0.1:4318/v1/metrics"
            return metrics(**(kwargs | {"endpoint": base + "/v1/metrics"}))

        monkeypatch.setattr(trace_exporter, "OTLPSpanExporter", trace_sink)
        monkeypatch.setattr(metric_exporter, "OTLPMetricExporter", metric_sink)
        monkeypatch.setattr(sampling, "TraceIdRatioBased", lambda _: sampling.ALWAYS_ON)
        monkeypatch.setenv("SHRIKE_OTEL_ENABLED", "true")
        monkeypatch.setenv("SHRIKE_DEPLOYMENT_NAME", "shrike-demo")
        monkeypatch.setenv("OTEL_RESOURCE_ATTRIBUTES", "secret=PRIVATE_SOURCE_SENTINEL")
        try:
            observability.configure("worker")
            observability.record(
                "scan", "ok", 0.1, correlation="11111111-1111-1111-1111-111111111111"
            )
            observability.record("PRIVATE_SOURCE_SENTINEL", "ok")
            observability.gauge("queue_pending", 2)
            observability.shutdown()
        finally:
            observability.shutdown()
            server.shutdown()
            thread.join(timeout=3)
    assert {path for path, _ in received} == {"/v1/traces", "/v1/metrics"}
    for path, body in received:
        message = (
            ExportTraceServiceRequest()
            if path.endswith("traces")
            else ExportMetricsServiceRequest()
        )
        message.ParseFromString(body)
        data = str(MessageToDict(message))
        assert "SENTINEL" not in data and "shrike-demo" in data
        if path.endswith("metrics"):
            assert "shrike.request_id" not in data
