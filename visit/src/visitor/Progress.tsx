// The journey at a glance: one numbered step per stop, done, current and
// coming, and a short summary of the stops when the tour is finished.
// Shared by the visitor page and the audio guide; uses their colours.
import type { Journey } from "./journey.ts";
import "./journey.css";

export function Progress({ journey }: { journey: Journey }) {
  if (journey.total === 0 || (journey.mode !== "live" && journey.mode !== "self")) return null;
  // Live: done and current follow the guide. Self-guided: the visitor.
  const at = journey.mode === "live" ? journey.livePosition! : journey.shownPosition!;
  return (
    <ol className="vx-steps" aria-label="Tour progress">
      {journey.stops.map((stop, i) => {
        const n = i + 1;
        const state = n < at ? "done" : n === at ? "current" : "coming";
        const viewing = n === journey.shownPosition && n !== at;
        const word = state === "done" ? "done" : state === "current" ? (journey.mode === "live" ? "now" : "here") : "coming";
        return (
          <li
            key={stop.ref}
            className={`vx-step vx-step-${state}${viewing ? " vx-step-viewing" : ""}`}
            aria-current={state === "current" ? "step" : undefined}
          >
            <span aria-hidden="true">{n}</span>
            <span className="vx-step-text">
              Stop {n}, {word}{viewing ? ", you are reading it" : ""}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

export function TourSummary({ journey }: { journey: Journey }) {
  return (
    <section aria-labelledby="vx-summary">
      <h2 id="vx-summary">Tour finished. Thank you for visiting</h2>
      {journey.total > 0 && (
        <>
          <p>You visited {journey.total === 1 ? "1 stop" : `${journey.total} stops`}:</p>
          <ol className="vx-summary">
            {journey.stops.map((stop) => (
              <li key={stop.ref}>{stop.title}</li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

/**
 * Previous stop / Next stop, and "Back to live stop" while the visitor reads
 * another stop during a live tour. onMove runs after each press, so a page
 * can speak or announce the stop it now shows.
 */
export function JourneyNav({ journey, onMove }: { journey: Journey; onMove?: () => void }) {
  if (journey.mode !== "live" && journey.mode !== "self") return null;
  const press = (action: () => void) => () => {
    action();
    onMove?.();
  };
  return (
    <nav className="vx-nav" aria-label="Other stops">
      {journey.lookingAround && (
        <button type="button" className="vx-nav-live" onClick={press(journey.backToLive)}>
          Back to live stop (stop {journey.livePosition})
        </button>
      )}
      <button type="button" className="vx-nav-small" onClick={press(journey.previous)} disabled={!journey.canPrevious}>
        Previous stop
      </button>
      <button type="button" className="vx-nav-small" onClick={press(journey.next)} disabled={!journey.canNext}>
        Next stop
      </button>
    </nav>
  );
}
