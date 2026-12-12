// AudioGuide: the blind visitor's audio guide for one tour.
//
// It follows the tour with the engine and, on each new stop: plays the
// "new stop" earcon, vibrates once, then reads "Stop N of M. <title>.", the
// audio description and the touch note. Visitors who use their own screen
// reader choose "My screen reader": VisitX stays silent and the live region
// carries the whole description instead.
//
// Everything the cloud sends is shown as React text, never as markup.
import { useCallback, useEffect, useRef, useState } from "react";
import { followTour, sendReply, type LinkStatus, type Snapshot } from "../engine/index.ts";
import { Earcons } from "./earcons.ts";
import { Keepalive } from "./keepalive.ts";
import { stopScript, type StopScript } from "./script.ts";
import { MAX_RATE, MIN_RATE, Speaker, speechSupported, type SpeakerState } from "./speech.ts";
import { readSetting, writeSetting } from "./storage.ts";
import { useJourney } from "../visitor/journey.ts";
import { JourneyNav, Progress, TourSummary } from "../visitor/Progress.tsx";
import "./audio.css";

export type Reader = "visitx" | "screenreader";

export type AudioGuideProps = {
  joinCode: string;
  /** The cloud API base; the engine's default (same origin) when omitted. */
  api?: string;
  /** The language the stops are written in, for the voice: "en" by default. */
  lang?: string;
};

const RATE_KEY = "visitx.audio.rate";
const READER_KEY = "visitx.audio.reader";

/** The audio guide's reply cards (docs/demo/reply-cards.json). */
const CARDS = [
  { id: "describe-again", label: "Please describe again" },
  { id: "help-moving", label: "I need help moving" },
  { id: "can-touch", label: "Can I touch it?" },
] as const;

function savedRate(): number {
  const value = Number(readSetting(RATE_KEY, "1"));
  return Number.isFinite(value) ? Math.min(MAX_RATE, Math.max(MIN_RATE, value)) : 1;
}

function savedReader(): Reader {
  if (!speechSupported()) return "screenreader";
  return readSetting(READER_KEY, "visitx") === "screenreader" ? "screenreader" : "visitx";
}

export function AudioGuide({ joinCode, api, lang = "en" }: AudioGuideProps) {
  const speaker = useRef<Speaker | null>(null);
  const earcons = useRef<Earcons | null>(null);
  const keepalive = useRef<Keepalive | null>(null);
  if (!speaker.current) speaker.current = new Speaker(lang);
  if (!earcons.current) earcons.current = new Earcons();
  if (!keepalive.current) keepalive.current = new Keepalive();

  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [started, setStarted] = useState(false);
  const [speaking, setSpeaking] = useState<SpeakerState>("idle");
  const [rate, setRate] = useState(savedRate);
  const [reader, setReader] = useState<Reader>(savedReader);
  const [liveText, setLiveText] = useState("");
  const [note, setNote] = useState("");
  const [sending, setSending] = useState("");
  const [showMore, setShowMore] = useState(false);

  const startedRef = useRef(false);
  const readerRef = useRef(reader);
  const scriptRef = useRef<StopScript | null>(null);
  const cueRef = useRef(0); // bumps on every cue: a stale cue never speaks
  const lastCueKey = useRef("");
  const lastStatus = useRef<LinkStatus | "loading">("loading");
  const navigated = useRef(false); // the visitor moved to another stop
  const headingRef = useRef<HTMLHeadingElement>(null);
  const moreRef = useRef<HTMLParagraphElement>(null);
  readerRef.current = reader;

  // ---- follow the tour --------------------------------------------------
  useEffect(() => {
    // format: the guide's Live page counts phones by format.
    const following = followTour(joinCode, setSnapshot, { ...(api ? { api } : {}), format: "audio" });
    return () => following.leave();
  }, [joinCode, api]);

  useEffect(() => {
    const s = speaker.current!;
    s.rate = rate;
    s.onState = (state) => {
      setSpeaking(state);
      keepalive.current?.setPlaying(state === "speaking");
    };
    return () => {
      s.onState = () => undefined;
    };
  }, [rate]);

  useEffect(() => () => {
    speaker.current?.cancel();
    keepalive.current?.stop();
  }, []);

  const journey = useJourney(snapshot);
  const total = journey.total;
  // The stop on screen (live, looked up, or self-guided) ...
  const stop = journey.shownStop;
  const position = journey.shownPosition;
  const script = stop && position ? stopScript(stop, position, total) : null;
  scriptRef.current = script;
  // ... and the guide's stop, which a cue announces.
  const liveStop = journey.mode === "live" ? snapshot?.stop ?? null : null;
  const livePosition = journey.livePosition;
  const liveScript = liveStop && livePosition ? stopScript(liveStop, livePosition, total) : null;
  const liveScriptRef = useRef<StopScript | null>(null);
  liveScriptRef.current = liveScript;
  const cueKey = liveScript ? `${livePosition}|${liveStop?.ref}` : "";

  /** The new-stop sequence: earcon, one vibration, then the words. */
  const playCue = useCallback(async (words: StopScript) => {
    const cue = ++cueRef.current;
    speaker.current!.cancel(); // a new cue always stops the old words
    setShowMore(false);
    await earcons.current!.newStop();
    if (cue !== cueRef.current) return; // another cue came during the chime
    navigator.vibrate?.(200);
    if (readerRef.current === "visitx") speaker.current!.speak(words.parts);
  }, []);

  // The live region changes once per stop (or when the reader changes),
  // so a screen reader hears each stop once. The region is always in the
  // page; it is emptied first and filled a moment later, so the new text is
  // always a change a screen reader notices, even if it matches the old.
  useEffect(() => {
    if (!script) return;
    const text = reader === "visitx" ? script.announce : script.full;
    setLiveText("");
    const timer = setTimeout(() => setLiveText(text), 150);
    return () => clearTimeout(timer);
  }, [journey.shownKey, reader]);

  // A cue from the guide: earcon, vibration, the live stop's words. (The
  // journey has already brought a visitor who was looking around back.)
  useEffect(() => {
    if (!cueKey || cueKey === lastCueKey.current) return;
    lastCueKey.current = cueKey;
    navigated.current = false;
    if (startedRef.current && liveScriptRef.current) void playCue(liveScriptRef.current);
  }, [cueKey, playCue]);

  // A stop the visitor moved to themselves: its words, without the cue sound.
  useEffect(() => {
    if (!navigated.current) return;
    navigated.current = false;
    const words = scriptRef.current;
    if (!words || !startedRef.current) return;
    cueRef.current++; // a pending cue never speaks over it
    setShowMore(false);
    if (readerRef.current === "visitx") speaker.current!.speak(words.parts);
  }, [journey.shownKey]);

  // The end of the tour, said once.
  const ended = journey.mode === "ended";
  useEffect(() => {
    if (!ended) return;
    setLiveText("Tour finished. Thank you for visiting.");
    if (startedRef.current && readerRef.current === "visitx") {
      speaker.current!.speak(["Tour finished. Thank you for visiting."]);
    }
  }, [ended]);

  // Connection earcons, driven by the engine's link status.
  const status = snapshot?.status ?? "loading";
  useEffect(() => {
    const before = lastStatus.current;
    lastStatus.current = status;
    if (!startedRef.current || before === status) return;
    if (status === "offline") {
      void earcons.current!.connectionLost();
      setNote("Connection lost. VisitX keeps trying; the last stop stays.");
    } else if (before === "offline") {
      void earcons.current!.backOnline();
      setNote("Back online.");
    }
  }, [status]);

  // ---- actions ------------------------------------------------------------
  const pause = useCallback(() => speaker.current!.pause(), []);
  const resume = useCallback(() => {
    const s = speaker.current!;
    if (s.state === "paused") s.resume();
    else if (s.state === "idle") s.replay();
  }, []);

  /** The current stop again: spoken, or re-announced for a screen reader. */
  const replay = useCallback(() => {
    const words = scriptRef.current;
    if (!words) return;
    if (readerRef.current === "visitx") {
      speaker.current!.speak(words.parts);
    } else {
      setLiveText("");
      setTimeout(() => setLiveText(words.full), 150);
    }
  }, []);

  async function start() {
    // Everything that needs a person's tap happens inside this tap.
    earcons.current!.unlock();
    speaker.current!.unlock(readerRef.current === "visitx" ? "Listening started." : " ");
    startedRef.current = true;
    setStarted(true);
    await keepalive.current!.start(snapshot?.tour?.tour.title ?? "VisitX tour", {
      play: resume,
      pause,
      replay,
    });
    headingRef.current?.focus();
    if (scriptRef.current) {
      lastCueKey.current = cueKey;
      void playCue(scriptRef.current);
    }
  }

  function moved() {
    navigated.current = true;
  }

  function changeRate(step: number) {
    const next = Math.min(MAX_RATE, Math.max(MIN_RATE, Math.round((rate + step) * 10) / 10));
    setRate(next);
    writeSetting(RATE_KEY, String(next));
    speaker.current!.setRate(next);
    setNote(`Speed ${next.toFixed(1)}`);
  }

  function changeReader(next: Reader) {
    setReader(next);
    writeSetting(READER_KEY, next);
    if (next === "screenreader") speaker.current!.cancel();
  }

  function moreDetail() {
    if (!script?.more) return;
    setShowMore(true);
    if (reader === "visitx") speaker.current!.speak([script.more]);
    else setTimeout(() => moreRef.current?.focus(), 0);
  }

  async function reply(card: (typeof CARDS)[number]) {
    if (sending) return;
    if (card.id === "describe-again") replay(); // heard at once, and the guide is told
    setSending(card.id);
    try {
      await sendReply(joinCode, { cardId: card.id }, api ? { api } : {});
      void earcons.current!.replySent();
      setNote(`Sent to your guide: ${card.label}`);
    } catch (error) {
      const problem = error as { status?: number; message?: string };
      const why =
        problem.status === 404
          ? "the tour is not live right now"
          : (problem.message ?? "it could not be sent");
      setNote(`Not sent: ${why}.`);
      if (readerRef.current === "visitx" && card.id !== "describe-again") {
        speaker.current!.speak([`Your reply was not sent.`]);
      }
    }
    setSending("");
  }

  // ---- view -------------------------------------------------------------
  const title = snapshot?.tour?.tour.title ?? "VisitX audio guide";
  let situation = "Loading the tour…";
  if (journey.mode === "error") situation = snapshot?.error ?? "The tour could not be loaded.";
  else if (journey.mode === "waiting") situation = "Waiting for your guide to start";

  return (
    <main className="vx-audio" lang={lang}>
      <h1 ref={headingRef} tabIndex={-1}>{title}</h1>

      {/* Polite: heard after the person's own speech or keys. */}
      <p className="vx-audio-live" aria-live="polite" aria-atomic="true">{liveText}</p>

      {!started && (
        <button type="button" className="vx-audio-start" onClick={() => void start()}>
          Tap to start listening
        </button>
      )}
      {!speechSupported() && (
        <p className="vx-audio-note">
          This browser cannot read aloud. Your own screen reader reads each stop instead.
        </p>
      )}

      {ended ? (
        <TourSummary journey={journey} />
      ) : (
      <section aria-labelledby="vx-audio-stop">
        <Progress journey={journey} />
        {journey.mode === "live" && journey.livePosition === 1 && !journey.lookingAround && (
          <p>Your guide moves the tour. Your phone follows.</p>
        )}
        {journey.mode === "self" && (
          <p>No guide is leading this tour right now. Move through the stops yourself.</p>
        )}
        <h2 id="vx-audio-stop">
          {script ? `Stop ${position} of ${total}: ${stop?.title}` : situation}
        </h2>
        {journey.mode === "waiting" && (
          <>
            <p>{title}. Keep this page open: it moves to the first stop when your guide starts.</p>
            <p>No guide with you? You can visit the stops on your own.</p>
            <button
              type="button"
              onClick={() => {
                moved();
                journey.startSelfGuided();
              }}
            >
              Explore the stops yourself
            </button>
          </>
        )}
        {journey.lookingAround && (
          <p>
            <strong>
              You are reading stop {position}. Your guide is at stop {journey.livePosition}.
            </strong>
          </p>
        )}
        {script && (
          <>
            {script.description && <p>{script.description}</p>}
            {script.touch && <p><strong>Touch:</strong> {script.touch}</p>}
            {script.sensory && <p><strong>Sensory note:</strong> {script.sensory}</p>}
            {showMore && script.more && (
              <p ref={moreRef} tabIndex={-1}><strong>More detail:</strong> {script.more}</p>
            )}
          </>
        )}
        <JourneyNav journey={journey} onMove={moved} />
      </section>
      )}

      {started && (
        <section aria-label="Listening controls" className="vx-audio-controls">
          {reader === "visitx" && (
            <button
              type="button"
              onClick={speaking === "speaking" ? pause : resume}
              disabled={!script}
            >
              {speaking === "speaking" ? "Pause" : speaking === "paused" ? "Resume" : "Play"}
            </button>
          )}
          <button type="button" onClick={replay} disabled={!script}>Replay stop</button>
          {reader === "visitx" && (
            <>
              <button type="button" onClick={() => changeRate(-0.1)} disabled={rate <= MIN_RATE}>
                Slower
              </button>
              <button type="button" onClick={() => changeRate(0.1)} disabled={rate >= MAX_RATE}>
                Faster
              </button>
            </>
          )}
          {script?.more && (
            <button type="button" onClick={moreDetail}>More detail</button>
          )}
        </section>
      )}

      <section aria-labelledby="vx-audio-reply" className="vx-audio-cards">
        <h2 id="vx-audio-reply">Reply to your guide</h2>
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

      <fieldset className="vx-audio-reader">
        <legend>Who reads aloud</legend>
        <label>
          <input
            type="radio"
            name="vx-reader"
            checked={reader === "visitx"}
            disabled={!speechSupported()}
            onChange={() => changeReader("visitx")}
          />
          VisitX
        </label>
        <label>
          <input
            type="radio"
            name="vx-reader"
            checked={reader === "screenreader"}
            onChange={() => changeReader("screenreader")}
          />
          My screen reader
        </label>
      </fieldset>

      <p className="vx-audio-note" role="status">{note}</p>
    </main>
  );
}
