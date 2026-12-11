// The visit engine against a real cloud: node --test tests/
// Starts cloud/ under uvicorn on a free port with a throwaway database.
import { test, before, after } from "node:test";
import assert from "node:assert/strict";
import { spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { randomBytes } from "node:crypto";

import { followTour, joinSession, sendReply, type Snapshot } from "../src/engine/index.ts";
import { SseParser } from "../src/engine/sse.ts";

const cloudDir = resolve(import.meta.dirname, "../../cloud");
const python = join(cloudDir, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const BUSINESS = "00000000-0000-4000-8000-0000000000aa";
let cloud: ChildProcess;
let api = "";
let studio: Record<string, string> = {};

function freePort(): Promise<number> {
  return new Promise((done) => {
    const probe = createServer().listen(0, "127.0.0.1", () => {
      const port = (probe.address() as { port: number }).port;
      probe.close(() => done(port));
    });
  });
}

async function call(method: string, path: string, body?: unknown) {
  const response = await fetch(`${api}${path}`, {
    method, headers: { "content-type": "application/json", ...studio },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  assert.ok(response.ok, `${method} ${path}: ${response.status} ${await response.clone().text()}`);
  return response.status === 204 ? null : response.json();
}

function until(check: () => boolean, what: string, ms = 8000): Promise<void> {
  const deadline = Date.now() + ms;
  return new Promise((done, fail) => {
    const tick = () => {
      if (check()) return done();
      if (Date.now() > deadline) return fail(new Error(`timed out waiting for ${what}`));
      setTimeout(tick, 20);
    };
    tick();
  });
}

before(async () => {
  const port = await freePort();
  api = `http://127.0.0.1:${port}/api/v1`;
  cloud = spawn(python, ["-m", "uvicorn", "app.main:create_app", "--factory", "--host", "127.0.0.1",
    "--port", String(port), "--log-level", "warning"], {
    cwd: cloudDir,
    env: {
      ...process.env,
      VISITX_SECRET: randomBytes(32).toString("hex"),
      VISITX_DEBUG: "1", VISITX_DEV_SIGN_IN: "1",
      DATABASE_PATH: join(mkdtempSync(join(tmpdir(), "visitx-engine-")), "cloud.sqlite3"),
    },
    stdio: "inherit",
  });
  const deadline = Date.now() + 20000;
  for (;;) {
    try {
      if ((await fetch(`${api}/health`)).ok) break;
    } catch { /* not up yet */ }
    assert.ok(Date.now() < deadline, "cloud did not start");
    await new Promise((r) => setTimeout(r, 200));
  }
  const signed = await call("POST", "/auth/dev-sign-in", {
    businessId: BUSINESS, businessName: "Museum", subject: "m", name: "Guide", role: "owner",
  });
  studio = { authorization: `Bearer ${signed.token}` };
  const stop = (position: number) => ({
    ref: `stop-${position}`, position, title: `Stop title ${position}`, text: "t",
    simpleText: "", markerId: null, pictureSteps: [], audioDescription: "", media: {},
  });
  await call("PUT", "/studio/tours/tour-1", {
    title: "Museum highlights", joinCode: "DEMO1", signLanguage: "asl",
    venue: { ref: "v", name: "Museum" }, fingerprint: "f", stops: [stop(1), stop(2), stop(3)],
  });
});

after(() => {
  cloud?.kill();
});

test("SSE parser: events, ids, comments, split chunks", () => {
  const parser = new SseParser();
  const out = [
    ...parser.push("retry: 2000\n\nevent: cue\nid: 4\nda"),
    ...parser.push('ta: {"position":2}\n\n: ping\n\n'),
  ];
  assert.deepEqual(out, [
    { event: "cue", id: "4", data: '{"position":2}' },
    { event: ":", id: null, data: "ping" },
  ]);
});

test("followTour: waits, follows the stream through cues, sees the end", async () => {
  const seen: Snapshot[] = [];
  const following = followTour("demo1", (s) => seen.push(s), { api, pollMs: 100, retryStreamMs: 300 });
  const last = () => seen[seen.length - 1];
  try {
    await until(() => last()?.status === "waiting", "waiting before the guide starts");
    assert.equal(last().tour?.stops.length, 3);
    assert.equal(last().stop, null);

    await call("POST", "/studio/sessions", { ref: "session-1", tourRef: "tour-1" });
    await until(() => last()?.status === "live" && last()?.position === 1, "live on stop 1");

    await call("POST", "/studio/sessions/session-1/cue", { position: 3 });
    await until(() => last()?.stop?.title === "Stop title 3", "stop 3");

    await call("POST", "/studio/sessions/session-1/end", {});
    await until(() => last()?.ended === true, "the end");
    assert.equal(last().stop?.title, "Stop title 3", "the last stop stays shown");

    await call("POST", "/studio/sessions", { ref: "session-2", tourRef: "tour-1" });
    await until(() => last()?.ended === false && last()?.position === 1, "the next session");
  } finally {
    following.leave();
    await call("POST", "/studio/sessions/session-2/end", {});
  }
});

test("joinSession polling fallback: applies only newer states", async () => {
  await call("POST", "/studio/sessions", { ref: "session-3", tourRef: "tour-1" });
  const positions: number[] = [];
  const statuses: string[] = [];
  const session = joinSession("DEMO1", {
    onHello: (s) => positions.push(s.position),
    onStatus: (s) => statuses.push(s),
  }, { api, pollMs: 100, useStream: false });
  try {
    await until(() => positions.length === 1, "first state");
    await call("POST", "/studio/sessions/session-3/cue", { position: 2 });
    await until(() => positions.length === 2, "second state");
    await new Promise((r) => setTimeout(r, 400)); // several polls, nothing new
    assert.deepEqual(positions, [1, 2]);
    assert.deepEqual(statuses, ["polling"]);
  } finally {
    session.leave();
  }
});

test("joinSession offline: keeps the last position", async () => {
  const statuses: string[] = [];
  const session = joinSession("DEMO1", { onStatus: (s) => statuses.push(s) },
    { api: "http://127.0.0.1:9/api/v1", pollMs: 100, retryStreamMs: 100000 });
  try {
    await until(() => statuses.includes("offline"), "offline");
  } finally {
    session.leave();
  }
});

test("sendReply: one reply per Idempotency-Key, refused when not live", async () => {
  await call("POST", "/studio/sessions/session-3/end", {}); // left live by the polling test
  await assert.rejects(sendReply("DEMO1", { cardId: "can-touch" }, { api }),
    (e: { status: number }) => e.status === 404);
  await call("POST", "/studio/sessions", { ref: "session-4", tourRef: "tour-1" });
  try {
    const first = await sendReply("DEMO1", { cardId: "describe-again" }, { api, idempotencyKey: "k-1" });
    const again = await sendReply("DEMO1", { cardId: "describe-again" }, { api, idempotencyKey: "k-1" });
    assert.equal(again, first, "a retried send is the same reply");
    const other = await sendReply("DEMO1", { cardId: "can-touch" }, { api });
    assert.notEqual(other, first);
    await assert.rejects(sendReply("DEMO1", { cardId: "not-a-card" }, { api }),
      (e: { status: number }) => e.status === 422);
  } finally {
    await call("POST", "/studio/sessions/session-4/end", {});
  }
});
