// Reading aloud with the Web Speech API.
//
// Text is spoken one sentence at a time: Chrome stops a single long
// utterance after about 15 seconds. Pause cancels and remembers the
// sentence, so Resume starts that sentence again; this behaves the same on
// every browser, where speechSynthesis.pause() does not.
export type SpeakerState = "idle" | "speaking" | "paused";

export const MIN_RATE = 0.8;
export const MAX_RATE = 1.3;
const LONGEST = 180; // characters in one utterance, at most

export function speechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window &&
    typeof SpeechSynthesisUtterance !== "undefined";
}

/** Sentences short enough to speak one by one. */
export function sentences(text: string): string[] {
  const out: string[] = [];
  for (const sentence of text.split(/(?<=[.!?])\s+/)) {
    const clean = sentence.trim();
    if (!clean) continue;
    if (clean.length <= LONGEST) {
      out.push(clean);
      continue;
    }
    // A very long sentence: break at commas, semicolons and colons.
    let piece = "";
    for (const part of clean.split(/(?<=[,;:])\s+/)) {
      if (piece && piece.length + part.length + 1 > LONGEST) {
        out.push(piece);
        piece = part;
      } else {
        piece = piece ? `${piece} ${part}` : part;
      }
    }
    if (piece) out.push(piece);
  }
  return out;
}

/** The clearest voice for a language: local and enhanced voices first. */
export function pickVoice(lang: string): SpeechSynthesisVoice | null {
  if (!speechSupported()) return null;
  const wanted = lang.toLowerCase();
  const prefix = wanted.split("-")[0];
  const local = (navigator.language || "").toLowerCase();
  let best: SpeechSynthesisVoice | null = null;
  let bestScore = -1;
  for (const voice of speechSynthesis.getVoices()) {
    const voiceLang = voice.lang.toLowerCase().replace("_", "-");
    if (voiceLang.split("-")[0] !== prefix) continue;
    let score = 0;
    if (/enhanced|premium|natural|neural/i.test(voice.name)) score += 4;
    if (voice.localService) score += 3; // keeps working offline, starts faster
    if (voiceLang === wanted || voiceLang === local) score += 2;
    if (voice.default) score += 1;
    if (score > bestScore) {
      best = voice;
      bestScore = score;
    }
  }
  return best;
}

export class Speaker {
  rate = 1;
  onState: (state: SpeakerState) => void = () => undefined;
  private lang: string;
  private voice: SpeechSynthesisVoice | null = null;
  private queue: string[] = [];
  private index = 0;
  private generation = 0; // bumps on every cancel: stale callbacks are ignored
  private current: SpeakerState = "idle";

  constructor(lang = "en") {
    this.lang = lang;
    if (speechSupported()) {
      this.voice = pickVoice(lang);
      // Chrome loads its voice list after the page; pick again when it arrives.
      speechSynthesis.addEventListener("voiceschanged", () => {
        this.voice = pickVoice(this.lang);
      });
    }
  }

  get state(): SpeakerState {
    return this.current;
  }

  get voiceName(): string {
    return this.voice?.name ?? "";
  }

  /** Call from a tap: some browsers speak only after a person's gesture. */
  unlock(text: string): void {
    this.speak([text]);
  }

  /** Speaks these texts in order, replacing whatever was being said. */
  speak(texts: string[]): void {
    this.queue = texts.flatMap(sentences);
    this.speakFrom(0);
  }

  pause(): void {
    if (this.current !== "speaking") return;
    this.stopNow();
    this.setState("paused");
  }

  resume(): void {
    if (this.current === "paused") this.speakFrom(this.index);
  }

  /** The last texts again, from the start. */
  replay(): void {
    if (this.queue.length) this.speakFrom(0);
  }

  cancel(): void {
    this.stopNow();
    this.setState("idle");
  }

  setRate(rate: number): void {
    this.rate = Math.min(MAX_RATE, Math.max(MIN_RATE, Math.round(rate * 10) / 10));
    // Heard at once: the sentence being spoken starts again at the new rate.
    if (this.current === "speaking") this.speakFrom(this.index);
  }

  private stopNow(): void {
    this.generation += 1;
    if (speechSupported()) speechSynthesis.cancel();
  }

  private speakFrom(start: number): void {
    this.stopNow();
    if (!speechSupported() || start >= this.queue.length) {
      this.setState("idle");
      return;
    }
    const generation = this.generation;
    this.index = start;
    this.setState("speaking");
    const next = () => {
      if (generation !== this.generation) return;
      if (this.index >= this.queue.length) {
        this.setState("idle");
        return;
      }
      const utterance = new SpeechSynthesisUtterance(this.queue[this.index]);
      utterance.lang = this.voice?.lang ?? this.lang;
      if (this.voice) utterance.voice = this.voice;
      utterance.rate = this.rate;
      const done = () => {
        if (generation !== this.generation) return;
        this.index += 1;
        next();
      };
      utterance.onend = done;
      utterance.onerror = (event) => {
        // "interrupted" and "canceled" come from our own cancel: ignore them.
        if (event.error === "interrupted" || event.error === "canceled") return;
        done();
      };
      speechSynthesis.speak(utterance);
    };
    // Chrome can drop an utterance queued in the same tick as cancel().
    setTimeout(next, 0);
  }

  private setState(state: SpeakerState): void {
    if (state === this.current) return;
    this.current = state;
    this.onState(state);
  }
}
