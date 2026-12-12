// What is said, and announced, for one stop.
import type { Stop } from "../engine/index.ts";

export type StopScript = {
  /** Spoken in order on each stop change: intro, description, touch note. */
  parts: string[];
  /** aria-live when VisitX reads aloud: "Stop N: title". */
  announce: string;
  /** aria-live when the visitor's screen reader reads: everything in parts. */
  full: string;
  /** The description shown on screen (audio description, else the text). */
  description: string;
  /** Touch note, "" when none. */
  touch: string;
  /** Sensory note, "" when none. */
  sensory: string;
  /** "More detail" (audio_more), "" when the stop has none. */
  more: string;
};

function sentence(text: string): string {
  const clean = text.trim();
  return /[.!?]$/.test(clean) ? clean : `${clean}.`;
}

/**
 * Text fit for visitors: drops every sentence that is a writer's note
 * ("CHECK: ...") or still holds a placeholder ("[EXIT LOCATION]"), so neither
 * is ever spoken or shown. The rest is kept as written.
 */
export function forVisitors(text: string | null | undefined): string {
  return (text ?? "")
    .trim()
    .split(/(?<=[.!?])\s+/)
    .filter((s) => s && !s.startsWith("CHECK:") && !s.includes("["))
    .join(" ");
}

export function stopScript(stop: Stop, position: number, total: number): StopScript {
  const title = stop.title.trim();
  const intro = `Stop ${position} of ${total}. ${sentence(title)}`;
  const description = forVisitors(stop.audioDescription) || forVisitors(stop.text);
  const touch = forVisitors(stop.touchNote);
  const parts = [intro, description, touch ? `Touch: ${sentence(touch)}` : ""].filter(Boolean);
  return {
    parts,
    announce: `Stop ${position}: ${title}`,
    full: parts.join(" "),
    description,
    touch,
    sensory: forVisitors(stop.sensoryNote),
    more: forVisitors(stop.audioMore),
  };
}
