// Shapes from docs/SPEC.md ("Published stop JSON", "Public", "Live stream").

export type Format = "sign" | "audio" | "picture" | "captions" | "text";

export type MediaFile = { url: string; bytes: number | null };

export type Stop = {
  ref: string;
  position: number;
  title: string;
  text: string;
  simpleText: string | null;
  markerId: number | null;
  pictureSteps: string[];
  audioDescription: string | null;
  signText?: string | null; // signed instead of text when present
  sensoryNote?: string | null; // noise, light, crowds at this stop
  touchNote?: string | null; // what may be touched, and how
  audioMore?: string | null; // extra description for audio listeners
  media: Partial<Record<"sign" | "audio" | "picture", MediaFile>>;
};

/** "Know before you go" (docs/SPEC.md): loud, bright and busy from 1 to 3. */
export type VisitArea = {
  name: string;
  photo: string;
  description: string;
  loud: 1 | 2 | 3;
  bright: 1 | 2 | 3;
  busy: 1 | 2 | 3;
};
export type VisitInfo = { areas: VisitArea[]; quietSpace: string };

export type Tour = {
  tour: { ref: string; title: string; venue: string; joinCode: string; signLanguage: string };
  stops: Stop[];
  visitInfo?: VisitInfo | null; // null or absent: the venue has not added it
  live: { position: number; status: "live" | "ended" } | null;
};

export type LiveState = { position: number; status: "live" | "ended"; seq: number; at: string };
export type Cue = { position: number; seq: number; at: string };
export type Caption = { text: string; final: boolean };
export type Alert = { type: "evacuate" | "pause" | "info"; message: string };
export type End = { seq: number; at: string };

/**
 * live: following the SSE stream. polling: the stream failed, asking
 * live/state every 2 s. waiting: the cloud answers, but no session of this
 * tour is live. offline: the cloud cannot be reached; the last stop stays.
 */
export type LinkStatus = "live" | "polling" | "waiting" | "offline";

export type SessionHandlers = {
  onHello?: (state: LiveState) => void;
  onCue?: (cue: Cue) => void;
  onCaption?: (caption: Caption) => void;
  onAlert?: (alert: Alert) => void;
  onEnd?: (end: End) => void;
  onStatus?: (status: LinkStatus) => void;
};

export class ApiProblem extends Error {
  status: number; // 0 when there was no answer
  problem: string; // the last segment of the problem type, "" when none
  constructor(status: number, problem: string, message: string) {
    super(message);
    this.status = status;
    this.problem = problem;
  }
}
