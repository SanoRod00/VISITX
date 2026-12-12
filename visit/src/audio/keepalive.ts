// Keeps the guide working with the screen off or the phone in a pocket:
// a screen Wake Lock (asked again whenever the page is visible again), and a
// silent looping <audio> so the Media Session API is active and earphone
// buttons reach the guide (play/pause, next/previous track).
export type MediaButtons = {
  play: () => void;
  pause: () => void;
  replay: () => void;
};

/** One second of silence as a WAV, made in memory: no file to fetch. */
function silentWav(): string {
  const rate = 8000;
  const samples = rate; // 1 s, 16-bit mono
  const buffer = new ArrayBuffer(44 + samples * 2);
  const view = new DataView(buffer);
  const text = (offset: number, value: string) => {
    for (let i = 0; i < value.length; i++) view.setUint8(offset + i, value.charCodeAt(i));
  };
  text(0, "RIFF");
  view.setUint32(4, 36 + samples * 2, true);
  text(8, "WAVE");
  text(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); // PCM
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, rate, true);
  view.setUint32(28, rate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  text(36, "data");
  view.setUint32(40, samples * 2, true);
  return URL.createObjectURL(new Blob([buffer], { type: "audio/wav" }));
}

export class Keepalive {
  private lock: WakeLockSentinel | null = null;
  private audio: HTMLAudioElement | null = null;
  private wanted = false;
  private onVisible = () => {
    if (document.visibilityState === "visible" && this.wanted) void this.requestLock();
  };

  /** Call from a tap. Each part is best effort: a browser without it still works. */
  async start(title: string, buttons: MediaButtons): Promise<void> {
    this.wanted = true;
    document.addEventListener("visibilitychange", this.onVisible);
    await this.requestLock();

    if (!this.audio) {
      this.audio = new Audio(silentWav());
      this.audio.loop = true;
      this.audio.setAttribute("aria-hidden", "true");
    }
    try {
      await this.audio.play();
    } catch {
      // Autoplay refused: earphone buttons will not reach the guide.
    }

    if ("mediaSession" in navigator) {
      const session = navigator.mediaSession;
      session.metadata = new MediaMetadata({ title, artist: "VisitX audio guide" });
      const set = (action: MediaSessionAction, handler: () => void) => {
        try {
          session.setActionHandler(action, handler);
        } catch {
          // This browser does not offer that button.
        }
      };
      set("play", () => {
        void this.audio?.play().catch(() => undefined);
        session.playbackState = "playing";
        buttons.play();
      });
      set("pause", () => {
        this.audio?.pause();
        session.playbackState = "paused";
        buttons.pause();
      });
      set("nexttrack", buttons.replay);
      set("previoustrack", buttons.replay);
      session.playbackState = "playing";
    }
  }

  /** Keeps the earphone play/pause state in step with the on-screen one. */
  setPlaying(playing: boolean): void {
    if ("mediaSession" in navigator) {
      navigator.mediaSession.playbackState = playing ? "playing" : "paused";
    }
  }

  stop(): void {
    this.wanted = false;
    document.removeEventListener("visibilitychange", this.onVisible);
    void this.lock?.release().catch(() => undefined);
    this.lock = null;
    this.audio?.pause();
  }

  get hasWakeLock(): boolean {
    return this.lock !== null && !this.lock.released;
  }

  private async requestLock(): Promise<void> {
    if (!("wakeLock" in navigator)) return;
    try {
      this.lock = await navigator.wakeLock.request("screen");
    } catch {
      this.lock = null; // refused (battery saver, hidden page): try again when visible
    }
  }
}
