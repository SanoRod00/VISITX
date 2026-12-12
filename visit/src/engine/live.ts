// joinSession: follow a tour's live session (docs/SPEC.md, "Live stream" and
// "Polling fallback").
//
// The stream is read with fetch so ": ping" comments count as signs of life.
// When it fails, or nothing (not even a ping) arrives for 20 s, the engine
// polls live/state every 2 s and tries the stream again every 30 s; when the
// stream delivers hello, polling stops. A state is applied only when its seq
// is newer than the last one applied. Offline, the last position stays.
import { DEFAULT_API, TUNNEL_HEADERS, cleanJoinCode, fetchLiveState } from "./api.ts";
import { SseParser, type SseMessage } from "./sse.ts";
import type {
  Alert, Caption, Cue, End, LinkStatus, LiveState, SessionHandlers,
} from "./types.ts";

export type SessionOptions = {
  api?: string;
  pollMs?: number; // live/state interval while the stream is down: 2000
  retryStreamMs?: number; // how often to try the stream again: 30000
  silenceMs?: number; // no bytes for this long means the stream is dead: 20000
  useStream?: boolean; // false: poll only (tests, browsers without streams)
  format?: string; // the format this phone follows, for the guide's count
};

export type Session = { leave(): void };

export function joinSession(
  joinCode: string,
  handlers: SessionHandlers,
  options: SessionOptions = {},
): Session {
  const code = cleanJoinCode(joinCode);
  const api = options.api ?? DEFAULT_API;
  const pollMs = options.pollMs ?? 2000;
  const retryStreamMs = options.retryStreamMs ?? 30000;
  const silenceMs = options.silenceMs ?? 20000;
  const useStream = options.useStream ?? typeof ReadableStream !== "undefined";

  let left = false;
  let lastSeq = -1;
  let wasLive = false; // a session was live and its end has not been seen
  let status: LinkStatus | null = null;
  let streaming = false;
  let streamAbort: AbortController | null = null;
  let pollTimer: ReturnType<typeof setInterval> | null = null;
  let polling = false;
  let pollAbort: AbortController | null = null;
  let retryTimer: ReturnType<typeof setTimeout> | null = null;

  function setStatus(next: LinkStatus) {
    if (left || next === status) return;
    status = next;
    handlers.onStatus?.(next);
  }

  function applyState(state: LiveState) {
    if (state.seq <= lastSeq) return;
    lastSeq = state.seq;
    if (state.status === "live") {
      wasLive = true;
      handlers.onHello?.(state);
    } else if (wasLive) {
      wasLive = false;
      handlers.onEnd?.({ seq: state.seq, at: state.at });
    }
  }

  function applyCue(cue: Cue) {
    if (cue.seq <= lastSeq) return;
    lastSeq = cue.seq;
    wasLive = true;
    handlers.onCue?.(cue);
  }

  function applyEnd(end: End) {
    if (end.seq <= lastSeq) return;
    lastSeq = end.seq;
    wasLive = false;
    handlers.onEnd?.(end);
  }

  /** The live session is gone without an end reaching us. */
  function lostSession() {
    if (!wasLive) return;
    wasLive = false;
    handlers.onEnd?.({ seq: lastSeq, at: "" });
  }

  // ---- polling --------------------------------------------------------

  async function pollOnce() {
    if (left || polling) return;
    polling = true;
    pollAbort = new AbortController();
    try {
      const state = await fetchLiveState(code, api, pollAbort.signal);
      if (left) return;
      const fromWaiting = status === "waiting" || status === null;
      applyState(state);
      if (!streaming) setStatus("polling");
      // A session just started: go to the stream now, not in 30 s.
      if (fromWaiting && useStream && !streaming) void stream();
    } catch (error) {
      if (left) return;
      const answer = error as { status?: number; problem?: string };
      if (answer.status === 404) {
        lostSession();
        setStatus("waiting");
      } else if (answer.status === 0) {
        setStatus("offline");
      } else if (!streaming) {
        setStatus("polling");
      }
    } finally {
      polling = false;
      pollAbort = null;
    }
  }

  function startPolling() {
    if (left || pollTimer !== null) return;
    void pollOnce();
    pollTimer = setInterval(() => void pollOnce(), pollMs);
  }

  function stopPolling() {
    if (pollTimer !== null) clearInterval(pollTimer);
    pollTimer = null;
    pollAbort?.abort();
  }

  // ---- the stream -----------------------------------------------------

  function scheduleStream() {
    if (left || !useStream || retryTimer !== null) return;
    retryTimer = setTimeout(() => {
      retryTimer = null;
      void stream();
    }, retryStreamMs);
  }

  function handle(message: SseMessage): "end" | null {
    if (message.event === ":") return null; // ping
    let data: unknown;
    try {
      data = JSON.parse(message.data);
    } catch {
      return null;
    }
    switch (message.event) {
      case "hello":
        // Applied only if newer, but either way the stream is up.
        stopPolling();
        if (retryTimer !== null) clearTimeout(retryTimer);
        retryTimer = null;
        setStatus("live");
        applyState(data as LiveState);
        return null;
      case "cue":
        applyCue(data as Cue);
        return null;
      case "caption":
        handlers.onCaption?.(data as Caption);
        return null;
      case "alert":
        handlers.onAlert?.(data as Alert);
        return null;
      case "end":
        applyEnd(data as End);
        return "end";
      default:
        return null;
    }
  }

  async function stream() {
    if (left || streaming) return;
    streaming = true;
    const abort = new AbortController();
    streamAbort = abort;
    let watchdog = setTimeout(() => abort.abort(), silenceMs);
    const alive = () => {
      clearTimeout(watchdog);
      watchdog = setTimeout(() => abort.abort(), silenceMs);
    };
    let outcome: "ended" | "not-live" | "failed" = "failed";
    try {
      const which = options.format ? `?format=${encodeURIComponent(options.format)}` : "";
      const response = await fetch(`${api}/tours/${code}/live/stream${which}`, {
        headers: { ...TUNNEL_HEADERS, Accept: "text/event-stream" },
        cache: "no-store",
        credentials: "omit",
        signal: abort.signal,
      });
      if (response.status === 404) {
        outcome = "not-live";
      } else if (response.ok && response.body) {
        const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
        const parser = new SseParser();
        reading: for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          alive();
          for (const message of parser.push(value)) {
            if (handle(message) === "end") {
              outcome = "ended";
              await reader.cancel().catch(() => undefined);
              break reading;
            }
          }
        }
      }
    } catch {
      // Network error, or the watchdog aborted a silent stream.
    } finally {
      clearTimeout(watchdog);
      streaming = false;
      streamAbort = null;
    }
    if (left) return;
    if (outcome === "not-live") {
      lostSession();
      setStatus("waiting");
    } else if (outcome === "ended") {
      setStatus("waiting");
    }
    // Watch for the next session, or for the stream to come back.
    startPolling();
    scheduleStream();
  }

  if (useStream) void stream();
  else startPolling();

  return {
    leave() {
      left = true;
      stopPolling();
      streamAbort?.abort();
      if (retryTimer !== null) clearTimeout(retryTimer);
      retryTimer = null;
    },
  };
}
