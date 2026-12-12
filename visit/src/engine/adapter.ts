// The real engine in the shape Teta's screens use (src/mocks/engine.ts and
// src/types.ts), so her screens run on the VisitX cloud unchanged.
// docs/INTEGRATION.md has the mapping:
//   stop.ref            -> stop.id
//   joinSession(code)   -> joinSession(sessionId), returning a leave function;
//                          the join code is the session id (TourResponse.sessionId)
//   stop.pictureSteps   -> media.picture.steps
//   link status         -> "live" | "reconnecting" | "offline"
//   tour.visitInfo      -> TourResponse.visitInfo (KnowBeforeScreen)
//   sendReply(code, r)  -> sendReply(sessionId, r)
// src/engine.ts picks this or the mocks (VITE_USE_MOCKS=true).
import type {
  AlertMessage,
  ConnectionStatus,
  Format,
  Stop as ScreenStop,
  TourResponse,
  VisitInfo as ScreenVisitInfo,
} from "../types.ts";
import { DEFAULT_API, TUNNEL_HEADERS, cleanJoinCode, fetchTour } from "./api.ts";
import { forVisitors } from "../audio/script.ts";
import { joinSession as joinLive } from "./live.ts";
import { sendReply as sendLive } from "./replies.ts";
import type { LinkStatus, Stop, Tour, VisitInfo } from "./types.ts";

/** The last tour loaded, so getStopMedia can answer by stop id. */
let current: Tour | null = null;

const IMAGE = /\.(png|jpe?g|gif|webp|avif|svg)(\?|$)/i;

function screenStop(stop: Stop): ScreenStop {
  const steps = (stop.pictureSteps ?? []).map((s) => forVisitors(s)).filter(Boolean);
  const picture = stop.media.picture;
  return {
    id: stop.ref,
    position: stop.position,
    title: stop.title,
    text: forVisitors(stop.text),
    simpleText: forVisitors(stop.simpleText) || forVisitors(stop.text),
    markerId: stop.markerId,
    status: "ready",
    media: {
      ...(stop.media.sign ? { sign: { url: stop.media.sign.url, bytes: stop.media.sign.bytes ?? 0 } } : {}),
      ...(stop.media.audio ? { audio: { url: stop.media.audio.url, bytes: stop.media.audio.bytes ?? 0 } } : {}),
      ...(steps.length > 0 || picture
        ? { picture: { url: picture?.url ?? "", bytes: picture?.bytes ?? 0, steps } }
        : {}),
    },
  };
}

/** Know before you go for KnowBeforeScreen; the cloud already checked it and dropped CHECK: notes. */
function screenVisitInfo(info: VisitInfo): ScreenVisitInfo {
  return {
    quietSpace: forVisitors(info.quietSpace ?? ""),
    areas: (info.areas ?? []).map((area) => ({
      name: forVisitors(area.name),
      photo: area.photo ?? "",
      description: forVisitors(area.description ?? ""),
      loud: area.loud,
      bright: area.bright,
      busy: area.busy,
    })),
  };
}

/** GET /tours/:code, as Teta's TourResponse. Throws the engine's ApiProblem (status 404: no tour). */
export async function fetchTourResponse(joinCode: string): Promise<TourResponse> {
  const code = cleanJoinCode(joinCode);
  const tour = await fetchTour(code);
  current = tour;
  return {
    tour: {
      id: tour.tour.ref,
      title: tour.tour.title,
      venue: tour.tour.venue,
      signLanguage: tour.tour.signLanguage,
    },
    stops: tour.stops.map(screenStop),
    sessionId: code, // the engine follows and replies by join code
    ...(tour.visitInfo ? { visitInfo: screenVisitInfo(tour.visitInfo) } : {}),
  };
}

/** A playable URL for one stop and format, or null (the screen falls back to text). */
export async function getStopMedia(stopId: string, format: Format): Promise<string | null> {
  const stop = current?.stops.find((s) => s.ref === stopId);
  if (!stop) return null;
  const url = stop.media[format === "sign" || format === "audio" || format === "picture" ? format : "sign"]?.url;
  if (!url || format === "captions" || format === "text") return null;
  if (url.includes("/mock/")) return null; // the mock provider writes no file
  if (format === "picture" && !IMAGE.test(url)) return null; // steps JSON, not a picture
  return url;
}

/**
 * Saves the tour's files for one format on the phone: GET /tours/:code/pack,
 * then each file once, which the service worker keeps (visitx-media).
 */
export async function downloadPack(
  joinCode: string,
  format: Format,
  onProgress: (loadedBytes: number, totalBytes: number) => void,
): Promise<{ totalBytes: number }> {
  const code = cleanJoinCode(joinCode);
  const answer = await fetch(`${DEFAULT_API}/tours/${code}/pack?format=${format}`, {
    headers: TUNNEL_HEADERS,
    cache: "no-store",
    credentials: "omit",
  });
  if (!answer.ok) throw new Error(`The trip pack could not be listed (${answer.status}).`);
  const pack = (await answer.json()) as { files: { url: string; bytes: number }[] };
  const files = pack.files.filter((f) => !f.url.includes("/mock/"));
  const total = files.reduce((sum, f) => sum + (f.bytes || 0), 0);
  let loaded = 0;
  onProgress(0, total);
  for (const file of files) {
    const got = await fetch(file.url, { headers: TUNNEL_HEADERS, credentials: "omit" });
    if (!got.ok) throw new Error(`A file of the trip pack could not be saved (${got.status}).`);
    await got.arrayBuffer();
    loaded += file.bytes || 0;
    onProgress(loaded, total);
  }
  return { totalBytes: total };
}

export type SessionHandlers = {
  onHello?: (data: { position: number }) => void;
  onCue?: (data: { position: number; at?: string }) => void;
  onCaption?: (data: { text: string; final: boolean }) => void;
  onAlert?: (data: AlertMessage) => void;
  onEnd?: () => void;
  onStatus?: (status: ConnectionStatus) => void;
};

const STATUS: Record<LinkStatus, ConnectionStatus> = {
  live: "live",
  polling: "live", // still following, by polling
  waiting: "reconnecting", // the cloud answers, the tour is not live yet
  offline: "offline",
};

/**
 * Follows the live tour. sessionId is the join code (TourResponse.sessionId).
 * format: the visitor's format, so the guide's Live page counts phones by it.
 */
export function joinSession(
  sessionId: string,
  handlers: SessionHandlers,
  options: { format?: Format | null } = {},
): () => void {
  const session = joinLive(sessionId, {
    onHello: (state) => handlers.onHello?.({ position: state.position }),
    onCue: (cue) => handlers.onCue?.({ position: cue.position, at: cue.at }),
    onCaption: (caption) => handlers.onCaption?.(caption),
    onAlert: (alert) => handlers.onAlert?.(alert),
    onEnd: () => handlers.onEnd?.(),
    onStatus: (status) => handlers.onStatus?.(STATUS[status]),
  }, options.format ? { format: options.format } : {});
  return () => session.leave();
}

/** A reply card or written reply. sessionId is the join code. */
export async function sendReply(
  sessionId: string,
  reply: { cardId: string } | { text: string },
): Promise<void> {
  await sendLive(sessionId, reply);
}

/** Not built yet: says so instead of inventing directions. */
export function startMarkerGuide({
  onSpeak,
}: {
  onSpeak: (text: string) => void;
  onArrive: (markerId: number) => void;
}): () => void {
  const timer = setTimeout(() => onSpeak("Walking directions are not available yet. Ask your guide."), 0);
  return () => clearTimeout(timer);
}

/** Not built yet: says so instead of inventing a description. */
export async function describePhoto(_stopId: string, _imageBlob: Blob): Promise<string> {
  return "Photo descriptions are not available yet. Ask your guide, or use the Please describe again card.";
}

/** No analytics are sent yet. */
export function logEvent(_type: string, _data: Record<string, unknown> = {}): void {}

