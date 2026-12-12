// VisitorView: one tour, followed live, in the format the visitor picks.
//
// Four big buttons: Sign video, Large captions, Text, Audio (Audio opens the
// audio guide's own page). Each format follows the guide's Next, shows the
// stop's sensory note first as a heads-up, and has the reply cards and a
// status line. Everything the cloud sends is shown as React text, never as
// markup, and writer's notes or [PLACEHOLDER]s are never shown (forVisitors).
import { useEffect, useRef, useState } from "react";
import { followTour, sendReply, type LinkStatus, type Snapshot } from "../engine/index.ts";
import { forVisitors } from "../audio/script.ts";

export type Format = "sign" | "captions" | "text";

const FORMATS: { id: Format | "audio"; label: string; hint: string }[] = [
  { id: "sign", label: "Sign video", hint: "A signed video of each stop, with captions" },
  { id: "captions", label: "Large captions", hint: "Short, simple words in large text" },
  { id: "text", label: "Text", hint: "The guide's full words" },
  { id: "audio", label: "Audio", hint: "Each stop read aloud, for blind visitors" },
];

/** The general reply cards (docs/demo/reply-cards.json). */
const CARDS = [
  { id: "yes", label: "Yes" },
  { id: "no", label: "No" },
  { id: "repeat", label: "Please repeat" },
  { id: "write", label: "Please write it down" },
  { id: "need-break", label: "I need a break" },
  { id: "toilet", label: "Where is the toilet?" },
  { id: "question", label: "I have a question" },
  { id: "help", label: "I need help" },
  { id: "help-moving", label: "I need help moving" },
] as const;

const LINK: Record<LinkStatus | "loading", string> = {
  loading: "Connecting to the tour…",
  live: "Following your guide.",
  polling: "Following your guide (slow connection).",
  waiting: "Waiting for your guide.",
  offline: "Connection lost. VisitX keeps trying; the last stop stays.",
};

export function isFormat(value: string | null): value is Format {
  return value === "sign" || value === "captions" || value === "text";
}

export type VisitorViewProps = {
  joinCode: string;
  initialFormat?: Format | null;
  /** The cloud API base; the engine's default (same origin) when omitted. */
  api?: string;
};

export function VisitorView({ joinCode, initialFormat = null, api }: VisitorViewProps) {
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [format, setFormat] = useState<Format | null>(initialFormat);
  const [announce, setAnnounce] = useState("");
  const [note, setNote] = useState("");
  const [sending, setSending] = useState("");
  const headingRef = useRef<HTMLHeadingElement>(null);

  // Follows again when the format changes, so the guide's Live page counts
  // this phone under the right format (the last snapshot stays meanwhile).
  useEffect(() => {
    const following = followTour(joinCode, setSnapshot, {
      ...(api ? { api } : {}),
      ...(format ? { format } : {}),
    });
    return () => following.leave();
  }, [joinCode, api, format]);

  const stop = snapshot?.stop ?? null;
  const position = snapshot?.position ?? null;
  const total = snapshot?.tour?.stops.length ?? 0;
  const ended = snapshot?.ended ?? false;
  const stopKey = stop && position ? `${position}|${stop.ref}` : "";

  // Each new stop is announced once: the region is always in the page, is
  // emptied, then filled a moment later.
  useEffect(() => {
    if (!stopKey || !stop) return;
    const text = `Stop ${position} of ${total}: ${stop.title}`;
    setAnnounce("");
    const timer = setTimeout(() => setAnnounce(text), 150);
    return () => clearTimeout(timer);
  }, [stopKey]);

  useEffect(() => {
    if (ended) setAnnounce("The tour has ended.");
  }, [ended]);

  function choose(id: Format | "audio") {
    if (id === "audio") {
      location.assign(`/audio.html?code=${joinCode}`);
      return;
    }
    setFormat(id);
    history.replaceState(null, "", `?code=${joinCode}&format=${id}`);
    setTimeout(() => headingRef.current?.focus(), 0);
  }

  function changeFormat() {
    setFormat(null);
    history.replaceState(null, "", `?code=${joinCode}`);
    setTimeout(() => headingRef.current?.focus(), 0);
  }

  async function reply(card: (typeof CARDS)[number]) {
    if (sending) return;
    setSending(card.id);
    try {
      await sendReply(joinCode, { cardId: card.id }, api ? { api } : {});
      setNote(`Sent to your guide: ${card.label}`);
    } catch (error) {
      const problem = error as { status?: number; message?: string };
      const why =
        problem.status === 404
          ? "the tour is not live right now"
          : (problem.message ?? "it could not be sent");
      setNote(`Not sent: ${why}.`);
    }
    setSending("");
  }

  const title = snapshot?.tour?.tour.title ?? "VisitX";
  let situation = "";
  if (snapshot?.error) situation = snapshot.error;
  else if (ended) situation = "The tour has ended. Thank you for visiting.";
  else if (!snapshot?.tour) situation = "Loading the tour…";
  else if (!stop) situation = "Waiting for the guide to start. This page moves on by itself.";

  const text = stop ? forVisitors(stop.text) : "";
  const simple = stop ? forVisitors(stop.simpleText) || text : "";
  const sensory = stop ? forVisitors(stop.sensoryNote) : "";
  const sign = stop?.media.sign?.url ?? "";
  const alert = snapshot?.alert ?? null;
  const caption = snapshot?.caption?.text ?? "";

  return (
    <main className="vx-visit">
      <h1 ref={headingRef} tabIndex={-1}>{title}</h1>

      <p className="vx-visit-live" aria-live="polite" aria-atomic="true">{announce}</p>

      {alert && (
        <p className="vx-visit-alert" role="alert">{alert.message}</p>
      )}

      {format === null ? (
        <section aria-labelledby="vx-visit-pick">
          <h2 id="vx-visit-pick">How would you like to follow the tour?</h2>
          <div className="vx-visit-formats">
            {FORMATS.map((f) => (
              <button key={f.id} type="button" onClick={() => choose(f.id)}>
                <span className="vx-visit-format">{f.label}</span>
                <span className="vx-visit-hint">{f.hint}</span>
              </button>
            ))}
          </div>
        </section>
      ) : (
        <section aria-labelledby="vx-visit-stop">
          <h2 id="vx-visit-stop">
            {stop && position ? `Stop ${position} of ${total}: ${stop.title}` : situation}
          </h2>
          {stop && !ended && (
            <>
              {sensory && (
                <p className="vx-visit-heads-up">
                  <strong>Heads-up:</strong> {sensory}
                </p>
              )}
              {format === "sign" && (
                <>
                  {sign ? (
                    <video
                      key={sign}
                      className="vx-visit-video"
                      src={sign}
                      controls
                      autoPlay
                      muted
                      playsInline
                      aria-label={`Signed video: ${stop.title}`}
                    />
                  ) : (
                    <p className="vx-visit-soon">Signed video coming soon</p>
                  )}
                  <p className="vx-visit-captions">{simple}</p>
                </>
              )}
              {format === "captions" && <p className="vx-visit-large">{simple}</p>}
              {format === "text" && <p>{text}</p>}
              {caption && (
                <p className="vx-visit-caption">
                  <strong>Guide:</strong> {caption}
                </p>
              )}
            </>
          )}
          {stop && (ended || snapshot?.error) && <p>{situation}</p>}
          <button type="button" className="vx-visit-change" onClick={changeFormat}>
            Change format
          </button>
        </section>
      )}

      <section aria-labelledby="vx-visit-reply" className="vx-visit-cards">
        <h2 id="vx-visit-reply">Reply to your guide</h2>
        {CARDS.map((card) => (
          <button
            key={card.id}
            type="button"
            onClick={() => void reply(card)}
            disabled={sending !== ""}
            aria-busy={sending === card.id}
          >
            {sending === card.id ? `Sending: ${card.label}` : card.label}
          </button>
        ))}
      </section>

      <p className="vx-visit-status" role="status">
        {note || (snapshot?.error ? snapshot.error : LINK[snapshot?.status ?? "loading"])}
      </p>
    </main>
  );
}
