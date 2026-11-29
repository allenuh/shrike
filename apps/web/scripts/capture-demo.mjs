/** Capture only a fresh credential-free seeded workspace on an owned loopback server. */
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { mkdir } from "node:fs/promises";
import { createServer } from "node:net";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const output = resolve(root, "../../docs/assets");
const socket = createServer();
socket.listen(0, "127.0.0.1");
await once(socket, "listening");
const port = socket.address().port;
await new Promise((done) => socket.close(done));
const origin = `http://127.0.0.1:${port}`;
const server = spawn(
  process.execPath,
  [
    resolve(root, "node_modules/next/dist/bin/next"),
    "start",
    "--hostname",
    "127.0.0.1",
    "--port",
    String(port),
  ],
  {
    cwd: root,
    windowsHide: true,
    env: {
      ...process.env,
      SHRIKE_WEB_MODE: "demo",
      SHRIKE_OTEL_ENABLED: "false",
      NEXT_TELEMETRY_DISABLED: "1",
    },
    stdio: ["ignore", "ignore", "ignore"],
  },
);
let browser;
try {
  const deadline = Date.now() + 45_000;
  while (true) {
    if (server.exitCode !== null)
      throw new Error("Demo server exited before readiness");
    try {
      const response = await fetch(`${origin}/api/backend/auth/session`, {
        signal: AbortSignal.timeout(1000),
      });
      assert.equal(response.status, 200);
      assert.equal((await response.json()).mode, "demo");
      break;
    } catch {
      if (Date.now() >= deadline)
        throw new Error("Demo server did not become ready");
      await new Promise((done) => setTimeout(done, 100));
    }
  }
  browser = await chromium.launch({
    channel:
      process.env.PLAYWRIGHT_CHANNEL ||
      (process.platform === "win32" ? "msedge" : undefined),
  });
  await mkdir(output, { recursive: true });
  for (const mobile of [false, true]) {
    const context = await browser.newContext({
      viewport: mobile
        ? { width: 390, height: 844 }
        : { width: 1440, height: 1000 },
      isMobile: mobile,
      timezoneId: "UTC",
      reducedMotion: "reduce",
    });
    await context.route("**/*", (route) =>
      new URL(route.request().url()).origin === origin
        ? route.continue()
        : route.abort(),
    );
    const page = await context.newPage();
    if (!mobile) {
      await page.goto(origin);
      await page
        .getByRole("heading", { name: "Every pull request, read twice." })
        .waitFor();
      await page
        .getByRole("link", { name: "Pull request #248", exact: true })
        .waitFor();
      await page.getByText("Read-only demo", { exact: true }).waitFor();
      await page.evaluate(() => document.fonts.ready);
      await page.screenshot({
        path: resolve(output, "dashboard-demo.png"),
        fullPage: true,
        animations: "disabled",
      });
    }
    await page.goto(`${origin}/reviews/00000000-0000-4000-8000-000000000100`);
    await page.getByText(/Illustrative seeded review/).waitFor();
    await page
      .getByRole("heading", { name: "src/storage.py", exact: true })
      .waitFor();
    assert.equal(
      await page.locator('a[href^="https://github.com/shrike-demo/"]').count(),
      0,
    );
    await page.evaluate(() => document.fonts.ready);
    await page.screenshot({
      path: resolve(
        output,
        mobile ? "review-demo-mobile.png" : "review-demo.png",
      ),
      fullPage: true,
      animations: "disabled",
    });
    await context.close();
  }
  console.log(
    JSON.stringify({
      screenshots: 3,
      mode: "synthetic-demo",
      external_requests: "blocked",
    }),
  );
} finally {
  try {
    await browser?.close();
  } finally {
    if (server.exitCode === null) {
      const exited = once(server, "exit");
      server.kill("SIGTERM");
      const timer = setTimeout(() => server.kill("SIGKILL"), 5000);
      timer.unref();
      try {
        await exited;
      } finally {
        clearTimeout(timer);
      }
    }
  }
}
