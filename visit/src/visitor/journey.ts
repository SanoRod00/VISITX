// useJourney: one tour as a journey, for the visitor page and the audio guide.
//
// - waiting: the tour is loaded, the guide has not started. The visitor may
//   start a self-guided visit instead.
// - live: the guide moves the tour. The visitor may look at other stops
//   (Previous / Next); "Back to live stop" returns, and so does the guide's
//   next cue, by itself.
// - self: no live session; the visitor moves through every stop. If the
//   guide starts meanwhile, the journey becomes live.
// - ended: the guide ended the tour.
import { useEffect, useState } from "react";
import type { Snapshot, Stop } from "../engine/index.ts";

export type JourneyMode = "loading" | "error" | "waiting" | "live" | "self" | "ended";

export type Journey = {
  mode: JourneyMode;
  stops: Stop[];
  total: number;
  /** The guide's stop (live), else null. */
  livePosition: number | null;
  /** The stop on screen: the live one, one the visitor looks at, or the self-guided one. */
  shownPosition: number | null;
  shownStop: Stop | null;
  /** Changes whenever another stop is shown, for announcing it once. */
  shownKey: string;
  /** Live, but the visitor is reading another stop. */
  lookingAround: boolean;
  canPrevious: boolean;
  canNext: boolean;
  previous(): void;
  next(): void;
  backToLive(): void;
  startSelfGuided(): void;
};

export function useJourney(snapshot: Snapshot | null): Journey {
  const [looking, setLooking] = useState<number | null>(null); // live: a stop other than the guide's
  const [selfGuided, setSelfGuided] = useState(false);
  const [selfPosition, setSelfPosition] = useState(1);

  const stops = snapshot?.tour?.stops ?? [];
  const total = stops.length;
  const livePosition = snapshot?.ended ? null : (snapshot?.position ?? null);

  // The guide's next cue brings the visitor back to the live stop.
  useEffect(() => {
    setLooking(null);
  }, [livePosition]);

  let mode: JourneyMode;
  if (!snapshot || (!snapshot.tour && !snapshot.error)) mode = "loading";
  else if (!snapshot.tour) mode = "error";
  else if (snapshot.ended) mode = "ended";
  else if (livePosition !== null && livePosition >= 1 && livePosition <= total) mode = "live";
  else if (selfGuided && total > 0) mode = "self";
  else mode = "waiting";

  let shownPosition: number | null = null;
  if (mode === "live") shownPosition = looking ?? livePosition;
  else if (mode === "self") shownPosition = Math.min(Math.max(selfPosition, 1), total);
  const shownStop = shownPosition !== null ? (stops[shownPosition - 1] ?? null) : null;

  const move = (step: number) => {
    if (shownPosition === null) return;
    const target = Math.min(Math.max(shownPosition + step, 1), total);
    if (mode === "live") setLooking(target === livePosition ? null : target);
    else if (mode === "self") setSelfPosition(target);
  };

  return {
    mode,
    stops,
    total,
    livePosition: mode === "live" ? livePosition : null,
    shownPosition,
    shownStop,
    shownKey: shownStop ? `${mode === "self" ? "self" : "live"}|${shownPosition}|${shownStop.ref}` : mode,
    lookingAround: mode === "live" && looking !== null && looking !== livePosition,
    canPrevious: shownPosition !== null && shownPosition > 1,
    canNext: shownPosition !== null && shownPosition < total,
    previous: () => move(-1),
    next: () => move(1),
    backToLive: () => setLooking(null),
    startSelfGuided: () => {
      setSelfGuided(true);
      setSelfPosition(1);
    },
  };
}
