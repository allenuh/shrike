/** Server-only manual spans. Never register automatic request/SDK instrumentation. */
import type { Tracer } from "@opentelemetry/api";

let pending: Promise<Tracer> | undefined;

async function tracer(): Promise<Tracer | undefined> {
  if (process.env.SHRIKE_OTEL_ENABLED !== "true") return undefined;
  pending ??= Promise.all([
    import("@opentelemetry/sdk-trace"),
    import("@opentelemetry/resources"),
    import("@opentelemetry/exporter-trace-otlp-http"),
  ]).then(([sdk, resources, exporter]) => {
    const provider = new sdk.TracerProvider({
      resource: resources.resourceFromAttributes({
        "service.name": "shrike-web",
      }),
      sampler: new sdk.TraceIdRatioBasedSampler(0.05),
      spanLimits: {
        attributeCountLimit: 4,
        eventCountLimit: 0,
        linkCountLimit: 0,
      },
      spanProcessors: [
        new sdk.BatchSpanProcessor({
          exporter: new exporter.OTLPTraceExporter({
            url: "http://127.0.0.1:4318/v1/traces",
            timeoutMillis: 1000,
          }),
          maxQueueSize: 256,
          maxExportBatchSize: 32,
          exportTimeoutMillis: 1000,
          scheduledDelayMillis: 5000,
        }),
      ],
    });
    // Deliberately not global: Next's built-in URL/query spans cannot enter this exporter.
    return provider.getTracer("shrike");
  });
  return pending;
}

export async function observeWeb(
  run: () => Promise<Response>,
): Promise<Response> {
  let span;
  try {
    span = (await tracer())?.startSpan("http", {
      attributes: { service: "web", stage: "http" },
    });
  } catch {
    // Optional instrumentation must never stop authentication or API reads.
  }
  try {
    const response = await run();
    span?.setAttribute("outcome", response.status >= 500 ? "error" : "ok");
    return response;
  } catch (error) {
    span?.setAttribute("outcome", "error");
    throw error;
  } finally {
    span?.end();
  }
}
