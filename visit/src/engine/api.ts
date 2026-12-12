// The cloud's public routes. Same origin as the visit site (docs/SPEC.md, Hosting).
import { ApiProblem, type LiveState, type Tour } from "./types.ts";

const env = (import.meta as unknown as { env?: Record<string, string | undefined> }).env;

/** "/api/v1" on the visit site's own origin unless VITE_VISITX_API says otherwise. */
export const DEFAULT_API = env?.VITE_VISITX_API || "/api/v1"; // empty means unset

/**
 * Sent with every request to the cloud. A free ngrok tunnel answers a
 * browser's request with its own warning page unless this header is present
 * (the requests omit cookies, so the visitor clicking through does not help).
 * Harmless anywhere else.
 */
export const TUNNEL_HEADERS: Record<string, string> = { "ngrok-skip-browser-warning": "1" };

const JOIN_CODE = /^[A-Za-z0-9]{4,12}$/;

export function cleanJoinCode(code: string): string {
  const clean = code.trim().toUpperCase();
  if (!JOIN_CODE.test(clean)) {
    throw new ApiProblem(422, "join-code-invalid", "A join code is 4 to 12 letters or digits.");
  }
  return clean;
}

export async function getJson<T>(url: string, signal?: AbortSignal): Promise<T> {
  let response: Response;
  try {
    response = await fetch(url, {
      headers: TUNNEL_HEADERS,
      cache: "no-store",
      credentials: "omit",
      signal,
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new ApiProblem(0, "", "The VisitX cloud cannot be reached.");
  }
  if (!response.ok) throw await problemOf(response);
  return (await response.json()) as T;
}

export async function problemOf(response: Response): Promise<ApiProblem> {
  let slug = "";
  let title = `Request failed (${response.status})`;
  try {
    const body = (await response.json()) as { type?: string; title?: string };
    slug = (body.type ?? "").split("/").pop() ?? "";
    title = body.title ?? title;
  } catch {
    // Not a problem document; status alone is enough.
  }
  return new ApiProblem(response.status, slug, title);
}

export function fetchTour(joinCode: string, api = DEFAULT_API): Promise<Tour> {
  return getJson<Tour>(`${api}/tours/${cleanJoinCode(joinCode)}`);
}

export function fetchLiveState(joinCode: string, api = DEFAULT_API, signal?: AbortSignal) {
  return getJson<LiveState>(`${api}/tours/${cleanJoinCode(joinCode)}/live/state`, signal);
}
