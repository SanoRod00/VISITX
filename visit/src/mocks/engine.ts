// Stand-ins for Sano's visit/src/engine. Same names and signatures as section 4 of the plan.
import type { AlertMessage, CaptionMessage, ConnectionStatus, Format } from '../types';
import { mockTour } from './data';

const wait = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export async function downloadPack(
  _joinCode: string,
  format: Format,
  onProgress: (loadedBytes: number, totalBytes: number) => void,
): Promise<{ totalBytes: number }> {
  const sizes: Record<Format, number> = {
    sign: 3_347_000,
    audio: 377_000,
    picture: 16_000,
    captions: 4_000,
    text: 4_000,
  };
  const total = sizes[format];
  const steps = 20;
  for (let i = 1; i <= steps; i++) {
    await wait(120);
    onProgress(Math.round((total * i) / steps), total);
  }
  return { totalBytes: total };
}

// Mock audio files don't exist, so audio returns null and the screen reads the text aloud instead.
export async function getStopMedia(stopId: string, format: Format): Promise<string | null> {
  const stop = mockTour.stops.find((s) => s.id === stopId);
  if (!stop || format === 'audio') return null;
  if (format === 'sign') return stop.media.sign?.url ?? null;
  if (format === 'picture') return stop.media.picture?.url ?? null;
  return null;
}

export type SessionHandlers = {
  onHello?: (data: { position: number }) => void;
  onCue?: (data: { position: number; at?: string }) => void;
  onCaption?: (data: CaptionMessage) => void;
  onAlert?: (data: AlertMessage) => void;
  onEnd?: () => void;
  onStatus?: (status: ConnectionStatus) => void;
};

const demoCaptions = [
  'Good morning everyone.',
  'Please keep your voices low from here.',
  'Any questions before we walk?',
  'Watch your step, the path is muddy.',
];

export function joinSession(_sessionId: string, handlers: SessionHandlers): () => void {
  let position = 1;
  let captionIndex = 0;
  const last = mockTour.stops.length;

  const cue = (to: number) => {
    position = Math.min(Math.max(to, 1), last);
    handlers.onCue?.({ position, at: new Date().toISOString() });
  };

  const startTimer = setTimeout(() => {
    handlers.onStatus?.('live');
    handlers.onHello?.({ position });
  }, 300);

  const cueTimer = setInterval(() => {
    if (position < last) cue(position + 1);
  }, 25_000);

  const captionTimer = setInterval(() => {
    handlers.onCaption?.({ text: demoCaptions[captionIndex % demoCaptions.length], final: true });
    captionIndex++;
  }, 9_000);

  // Lets us play the guide from the browser console while testing: visitx.cue(3), visitx.alert()
  (window as unknown as { visitx: unknown }).visitx = {
    cue,
    caption: (text: string) => handlers.onCaption?.({ text, final: true }),
    alert: () => handlers.onAlert?.({ type: 'fire', message: 'Fire alarm. Please follow staff to the exit.' }),
    end: () => handlers.onEnd?.(),
    offline: () => handlers.onStatus?.('offline'),
    online: () => handlers.onStatus?.('live'),
  };

  return () => {
    clearTimeout(startTimer);
    clearInterval(cueTimer);
    clearInterval(captionTimer);
  };
}

export function cueFlash({ calm }: { calm: boolean }): void {
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const el = document.createElement('div');
  el.className = calm || reduced ? 'cue-border' : 'cue-flash';
  el.setAttribute('aria-hidden', 'true');
  document.body.appendChild(el);
  setTimeout(() => el.remove(), calm || reduced ? 1200 : 350);
  if (!calm && 'vibrate' in navigator) navigator.vibrate(200);
}

export async function sendReply(
  _sessionId: string,
  reply: { cardId: string } | { text: string },
): Promise<void> {
  await wait(400);
  console.info('[mock] reply sent', reply);
}

export function startMarkerGuide({
  onSpeak,
  onArrive,
}: {
  onSpeak: (text: string) => void;
  onArrive: (markerId: number) => void;
}): () => void {
  const lines = ['Exhibit 2, three metres ahead, slightly left.', 'Exhibit 2, two metres ahead.', 'Exhibit 2, one metre ahead.'];
  const timers = lines.map((line, i) => setTimeout(() => onSpeak(line), i * 2500));
  timers.push(setTimeout(() => onArrive(2), lines.length * 2500));
  return () => timers.forEach(clearTimeout);
}

export async function describePhoto(stopId: string, _imageBlob: Blob): Promise<string> {
  await wait(1200);
  const stop = mockTour.stops.find((s) => s.id === stopId);
  return `This looks like the area for ${stop?.title ?? 'this stop'}. I can see green forest and a path. I am not completely sure.`;
}

export function enableSoundAlerts(onAlarm: () => void): () => void {
  (window as unknown as { visitxAlarm: () => void }).visitxAlarm = onAlarm;
  return () => {
    delete (window as unknown as { visitxAlarm?: () => void }).visitxAlarm;
  };
}

export function logEvent(type: string, data: Record<string, unknown> = {}): void {
  console.info('[mock] event', type, data);
}
