// sendReply: a visitor's reply card or short text to the guide
// (docs/SPEC.md, POST /tours/:code/live/replies).
//
// Each reply carries an Idempotency-Key made once per send, so a retry after
// a lost answer is the same reply, never two. The visitor id is a random id
// kept on this phone; it names no one.
import { DEFAULT_API, TUNNEL_HEADERS, cleanJoinCode, problemOf } from "./api.ts";
import { ApiProblem } from "./types.ts";

const VISITOR_KEY = "visitx.visitorId";

function randomId(bytes = 16): string {
  const data = new Uint8Array(bytes);
  crypto.getRandomValues(data);
  return Array.from(data, (b) => b.toString(16).padStart(2, "0")).join("");
}

/** This phone's anonymous visitor id, made once and kept when storage allows. */
export function visitorId(): string {
  try {
    const kept = localStorage.getItem(VISITOR_KEY);
    if (kept && /^[A-Za-z0-9_-]{8,64}$/.test(kept)) return kept;
    const made = randomId();
    localStorage.setItem(VISITOR_KEY, made);
    return made;
  } catch {
    // Private mode or storage blocked: one id for this page's life.
    return (memoryId ??= randomId());
  }
}
let memoryId: string | undefined;

export type Reply = { cardId: string } | { text: string };

export type ReplyOptions = {
  api?: string;
  idempotencyKey?: string; // pass the same key to retry the same reply
  retries?: number; // extra tries after a network failure: 1
};

/** Sends one reply and resolves with the cloud's reply id. */
export async function sendReply(
  joinCode: string,
  reply: Reply,
  options: ReplyOptions = {},
): Promise<string> {
  const code = cleanJoinCode(joinCode);
  const api = options.api ?? DEFAULT_API;
  const key = options.idempotencyKey ?? randomId();
  const body = JSON.stringify({ visitorId: visitorId(), ...reply, website: "" });
  let tries = (options.retries ?? 1) + 1;
  for (;;) {
    tries -= 1;
    let response: Response;
    try {
      response = await fetch(`${api}/tours/${code}/live/replies`, {
        method: "POST",
        headers: { ...TUNNEL_HEADERS, "Content-Type": "application/json", "Idempotency-Key": key },
        body,
        cache: "no-store",
        credentials: "omit",
      });
    } catch {
      if (tries > 0) continue; // the same key: the cloud keeps it one reply
      throw new ApiProblem(0, "", "Your reply could not be sent. Check the connection.");
    }
    if (!response.ok) throw await problemOf(response);
    return ((await response.json()) as { id: string }).id;
  }
}
