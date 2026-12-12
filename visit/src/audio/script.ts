// What is said, and announced, for one stop.
import type { Stop } from "../engine/index.ts";

export type StopScript = {
  /** Spoken in order on each stop change: intro, description, touch note. */
  parts: string[];
  /** aria-live when VisitX reads aloud: "Stop N: title". */
  announce: string;
  /** aria-live when the visitor's screen reader reads: everything in parts. */
  full: string;
  /** "More detail" (audio_more), "" when the stop has none. */
  more: string;
};

function sentence(text: string): string {
  const clean = text.trim();
  return /[.!?]$/.test(clean) ? clean : `${clean}.`;
}

export function stopScript(stop: Stop, position: number, total: number): StopScript {
  const title = stop.title.trim();
  const intro = `Stop ${position} of ${total}. ${sentence(title)}`;
  const description = (stop.audioDescription ?? "").trim() || stop.text.trim();
  const touch = (stop.touchNote ?? "").trim();
  const parts = [intro, description, touch ? `Touch: ${sentence(touch)}` : ""].filter(Boolean);
  return {
    parts,
    announce: `Stop ${position}: ${title}`,
    full: parts.join(" "),
    more: (stop.audioMore ?? "").trim(),
  };
}
