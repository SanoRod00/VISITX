// Short sounds made with the Web Audio API: no files, gentle volume, and
// each plays once per event (never repeats or loops).
type Note = { freq: number; at: number; length: number; type?: OscillatorType };

const VOLUME = 0.12; // gentle: well under speech

export class Earcons {
  private context: AudioContext | null = null;

  /** Call from a tap: browsers only start audio after a person's gesture. */
  unlock(): void {
    if (!this.context) {
      const Context =
        window.AudioContext ??
        (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
      if (!Context) return;
      this.context = new Context();
    }
    void this.context.resume().catch(() => undefined);
  }

  /** Two rising notes for a new stop. Resolves when it has finished. */
  newStop(): Promise<void> {
    return this.play([
      { freq: 660, at: 0, length: 0.16 },
      { freq: 880, at: 0.2, length: 0.22 },
    ], 0.9);
  }

  /** A soft tick: the reply reached the cloud. */
  replySent(): Promise<void> {
    return this.play([{ freq: 1400, at: 0, length: 0.05, type: "triangle" }], 0.6);
  }

  /** One low tone: the connection was lost. */
  connectionLost(): Promise<void> {
    return this.play([{ freq: 220, at: 0, length: 0.45 }], 1);
  }

  /** A bright pair: back online. */
  backOnline(): Promise<void> {
    return this.play([
      { freq: 988, at: 0, length: 0.1 },
      { freq: 1319, at: 0.12, length: 0.16 },
    ], 0.9);
  }

  private play(notes: Note[], loudness: number): Promise<void> {
    const context = this.context;
    if (!context || context.state !== "running") return Promise.resolve();
    const start = context.currentTime + 0.02;
    let end = start;
    for (const note of notes) {
      const oscillator = context.createOscillator();
      const gain = context.createGain();
      oscillator.type = note.type ?? "sine";
      oscillator.frequency.value = note.freq;
      const from = start + note.at;
      const to = from + note.length;
      // A short ramp in and out: no clicks.
      gain.gain.setValueAtTime(0, from);
      gain.gain.linearRampToValueAtTime(VOLUME * loudness, from + 0.015);
      gain.gain.setValueAtTime(VOLUME * loudness, to - 0.03);
      gain.gain.linearRampToValueAtTime(0, to);
      oscillator.connect(gain).connect(context.destination);
      oscillator.start(from);
      oscillator.stop(to + 0.01);
      end = Math.max(end, to);
    }
    const ms = Math.ceil((end - context.currentTime) * 1000) + 30;
    return new Promise((done) => setTimeout(done, ms));
  }
}
