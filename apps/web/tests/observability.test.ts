import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const spies = vi.hoisted(() => ({
  provider: vi.fn(),
  processor: vi.fn(),
  exporter: vi.fn(),
  resource: vi.fn(),
  start: vi.fn(),
  attribute: vi.fn(),
  end: vi.fn(),
}));
vi.mock("@opentelemetry/sdk-trace", () => ({
  TracerProvider: class {
    constructor(options: unknown) {
      spies.provider(options);
    }
    getTracer() {
      return { startSpan: spies.start };
    }
  },
  BatchSpanProcessor: class {
    constructor(options: unknown) {
      spies.processor(options);
    }
  },
  TraceIdRatioBasedSampler: class {},
}));
vi.mock("@opentelemetry/resources", () => ({
  resourceFromAttributes: spies.resource,
}));
vi.mock("@opentelemetry/exporter-trace-otlp-http", () => ({
  OTLPTraceExporter: class {
    constructor(options: unknown) {
      spies.exporter(options);
    }
  },
}));

beforeEach(() => {
  vi.resetModules();
  vi.clearAllMocks();
  spies.start.mockReturnValue({
    setAttribute: spies.attribute,
    end: spies.end,
  });
});
afterEach(() => vi.unstubAllEnvs());

describe("server telemetry boundary", () => {
  it("does no instrumentation by default", async () => {
    vi.stubEnv("SHRIKE_OTEL_ENABLED", "false");
    const { observeWeb } = await import("../src/lib/observability");
    expect((await observeWeb(async () => new Response("ok"))).status).toBe(200);
    expect(spies.provider).not.toHaveBeenCalled();
  });
  it("exports only fixed attributes to a bounded loopback collector", async () => {
    vi.stubEnv("SHRIKE_OTEL_ENABLED", "true");
    vi.stubEnv("OTEL_RESOURCE_ATTRIBUTES", "secret=PRIVATE_SECRET_SENTINEL");
    const { observeWeb } = await import("../src/lib/observability");
    await observeWeb(
      async () =>
        new Response("PRIVATE_SOURCE_SENTINEL", {
          headers: { "Set-Cookie": "PRIVATE_COOKIE_SENTINEL" },
        }),
    );
    expect(spies.resource).toHaveBeenCalledWith({
      "service.name": "shrike-web",
    });
    expect(spies.start).toHaveBeenCalledWith("http", {
      attributes: { service: "web", stage: "http" },
    });
    expect(spies.attribute).toHaveBeenCalledWith("outcome", "ok");
    expect(spies.exporter).toHaveBeenCalledWith({
      url: "http://127.0.0.1:4318/v1/traces",
      timeoutMillis: 1000,
    });
    expect(spies.processor.mock.calls[0][0]).toMatchObject({
      maxQueueSize: 256,
      maxExportBatchSize: 32,
      exportTimeoutMillis: 1000,
    });
    expect(JSON.stringify(spies.provider.mock.calls)).not.toContain("SENTINEL");
    expect(spies.end).toHaveBeenCalledOnce();
  });
  it("does not serialize exceptions or block requests on telemetry initialization failure", async () => {
    vi.stubEnv("SHRIKE_OTEL_ENABLED", "true");
    spies.provider.mockImplementationOnce(() => {
      throw new Error("PRIVATE_TOKEN_SENTINEL");
    });
    const { observeWeb } = await import("../src/lib/observability");
    expect((await observeWeb(async () => new Response("ok"))).status).toBe(200);
    expect(spies.attribute).not.toHaveBeenCalled();
  });
});
