// Every engine request carries ngrok-skip-browser-warning, so a free ngrok
// tunnel never answers with its warning page: node --test tests/headers.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";

import { fetchTour, joinSession, sendReply } from "../src/engine/index.ts";

test("every request to the cloud skips the tunnel's warning page", async () => {
  const seen: string[] = [];
  const real = globalThis.fetch;
  globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
    const headers = new Headers(init?.headers);
    seen.push(`${new URL(String(input), "https://x.test").pathname} ${headers.get("ngrok-skip-browser-warning")}`);
    return new Response(JSON.stringify({ type: "about:blank", title: "no", status: 404 }), {
      status: 404, headers: { "Content-Type": "application/problem+json" },
    });
  }) as typeof fetch;
  try {
    await fetchTour("DEMO1").catch(() => undefined);
    await sendReply("DEMO1", { cardId: "yes" }, { retries: 0 }).catch(() => undefined);
    const session = joinSession("DEMO1", {});
    await new Promise((r) => setTimeout(r, 200));
    session.leave();
  } finally {
    globalThis.fetch = real;
  }
  assert.ok(seen.some((s) => s.startsWith("/api/v1/tours/DEMO1 ")), seen.join(", "));
  assert.ok(seen.some((s) => s.includes("/live/replies")), seen.join(", "));
  assert.ok(seen.some((s) => s.includes("/live/stream") || s.includes("/live/state")), seen.join(", "));
  for (const s of seen) assert.ok(s.endsWith(" 1"), s);
});
